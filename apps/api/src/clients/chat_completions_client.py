"""The AiGateway over OpenAI-style Chat Completions, as Amazon Bedrock serves open-weight models
(Kimi K2.5) at bedrock-mantle with a Bedrock API key. AWS runs the model; its maker never sees
the request.

Like the Anthropic gateway, it sends everything inline (no file uploads, no stored responses),
and logs only an error's type and status, never what was sent or received. The model takes
pictures, not PDFs, so a scanned PDF goes as the pictures its pages are made of.
"""

import asyncio
import base64
import io
import json
import time
from logging import Logger
from typing import Any

import httpx2
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from clients.bedrock_retention import BedrockRetentionGuard
from services.ai_trace import redacted
from services.ai_types import AiCall, ChatTurn, Document, MerchantGuess, Reply, Trace, Usage
from services.errors import (
    AiAnswerUnreadable,
    AiBusy,
    AiKeyRejected,
    AiRefused,
    AiRequestRejected,
    AiUnavailable,
    StatementUnreadable,
)
from services.prompts import descriptors_message, merchant_guess_schema

_TIMEOUT_SECONDS = 180.0
_READ_INSTRUCTION = "Copy every charge on this statement into the table."
_CHECK_PROMPT = "Reply with OK."
_MAX_PAGES = 30
_RETRY_STATUSES = {429, 500, 502, 503, 504}
_IMAGE_TYPES = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


def _data_url(data: bytes, media_type: str) -> dict[str, Any]:
    encoded = base64.standard_b64encode(data).decode("ascii")
    return {"type": "image_url", "image_url": {"url": f"data:{media_type};base64,{encoded}"}}


def _page_images(pdf: bytes) -> list[dict[str, Any]]:
    """The largest picture on each page of a scanned PDF (a scan is one picture per page)."""
    try:
        reader = PdfReader(io.BytesIO(pdf))
        pages = []
        for page in reader.pages[:_MAX_PAGES]:
            images = [i for i in page.images if i.name.rsplit(".", 1)[-1].lower() in _IMAGE_TYPES]
            if images:
                biggest = max(images, key=lambda i: len(i.data))
                kind = _IMAGE_TYPES[biggest.name.rsplit(".", 1)[-1].lower()]
                pages.append(_data_url(biggest.data, kind))
    except (PdfReadError, ValueError, KeyError) as error:
        raise AiRequestRejected("the scan's pages couldn't be read as pictures") from error
    if not pages:
        raise AiRequestRejected("the scan has no pictures this model can read")
    return pages


def _source_parts(source: Document | str) -> list[dict[str, Any]]:
    if isinstance(source, str):
        return [{"type": "text", "text": f"<statement>\n{source}\n</statement>"}]
    if source.media_type == "application/pdf":
        return _page_images(source.data)
    return [_data_url(source.data, source.media_type)]


def _guess_format(categories: list[str]) -> dict[str, Any]:
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "merchant_guesses",
            "strict": True,
            "schema": merchant_guess_schema(categories),
        },
    }


def _text_of(body: dict[str, Any]) -> str:
    choice = (body.get("choices") or [{}])[0]
    if choice.get("finish_reason") == "content_filter":
        raise AiRefused("content_filter")
    return ((choice.get("message") or {}).get("content") or "").strip()


def _usage(body: dict[str, Any]) -> Usage:
    usage = body.get("usage") or {}
    return Usage(
        input_tokens=int(usage.get("prompt_tokens") or 0),
        output_tokens=int(usage.get("completion_tokens") or 0),
    )


def _trace(request: dict[str, Any], body: dict[str, Any], duration_ms: int) -> Trace:
    """The request and the raw answer, for the nerd view."""
    choice = (body.get("choices") or [{}])[0]
    usage = body.get("usage") or {}
    details = usage.get("prompt_tokens_details") or {}
    return Trace(
        request=redacted(request),
        response=str((choice.get("message") or {}).get("content") or ""),
        stop_reason=str(choice.get("finish_reason") or ""),
        request_id=str(body.get("id") or ""),
        model=str(body.get("model") or request.get("model") or ""),
        cached_tokens=int(details.get("cached_tokens") or 0),
        duration_ms=duration_ms,
    )


class ChatCompletionsGateway:
    """Implements AiGateway for an OpenAI-style Chat Completions host. `transport`,
    `max_retries` and `retry_delay` let tests replace the network."""

    def __init__(
        self,
        logger: Logger,
        base_url: str,
        transport: httpx2.AsyncBaseTransport | None = None,
        max_retries: int = 2,
        retry_delay: float = 1.0,
        retention: BedrockRetentionGuard | None = None,
    ) -> None:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        self._logger = logger
        self._retention = retention
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._transport = transport
        self._max_retries = max_retries
        self._retry_delay = retry_delay

    async def _ask(self, call: AiCall, request: dict[str, Any]) -> tuple[dict[str, Any], Trace]:
        """Post a request; the answer's body and its trace."""
        started = time.perf_counter()
        body = await self._post(call, request)
        return body, _trace(request, body, int((time.perf_counter() - started) * 1000))

    async def _post(self, call: AiCall, body: dict[str, Any]) -> dict[str, Any]:
        if self._retention is not None:
            await self._retention.ensure_none(call.api_key, call.model)
        headers = {"Authorization": f"Bearer {call.api_key}"}
        async with httpx2.AsyncClient(transport=self._transport, timeout=_TIMEOUT_SECONDS) as http:
            for attempt in range(self._max_retries + 1):
                try:
                    response = await http.post(self._url, headers=headers, json=body)
                except httpx2.HTTPError as error:
                    if attempt == self._max_retries:
                        raise AiUnavailable(type(error).__name__) from error
                    await asyncio.sleep(self._retry_delay * (attempt + 1))
                    continue
                if response.status_code in _RETRY_STATUSES and attempt < self._max_retries:
                    await asyncio.sleep(self._retry_delay * (attempt + 1))
                    continue
                return self._checked(response)
        raise AiUnavailable("no answer")  # pragma: no cover - the loop always returns or raises

    def _checked(self, response: httpx2.Response) -> dict[str, Any]:
        """The body of a good answer, or the domain error for a bad one. Error bodies can quote
        the request, so only the status is logged."""
        status = response.status_code
        if status in (401, 403, 404):
            raise AiKeyRejected(f"status {status}")
        if status == 429:
            raise AiBusy("status 429")
        if status in (400, 413, 422):
            self._logger.warning("The AI provider rejected a request (%s)", status)
            raise AiRequestRejected(f"status {status}")
        if status >= 400:
            raise AiUnavailable(f"status {status}")
        try:
            body = response.json()
        except ValueError as error:
            raise AiUnavailable("not JSON") from error
        if not isinstance(body, dict):
            raise AiUnavailable("not an object")
        return body

    def _body(self, call: AiCall, system: str, user: Any) -> dict[str, Any]:
        return {
            "model": call.model,
            "max_tokens": call.max_tokens,
            # Copying a table wants the same answer every time, not variety.
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }

    async def check(self, call: AiCall) -> None:
        """Whether the key can use the model: a one-line message, no data of the person's."""
        await self._post(
            call,
            {
                "model": call.model,
                "max_tokens": 16,
                "messages": [{"role": "user", "content": _CHECK_PROMPT}],
            },
        )

    async def read_statement(self, call: AiCall, source: Document | str, system: str) -> Reply[str]:
        """The statement as a markdown table, exactly as the model wrote it."""
        parts = _source_parts(source) + [{"type": "text", "text": _READ_INSTRUCTION}]
        body, trace = await self._ask(call, self._body(call, system, parts))
        if trace.stop_reason == "length":
            self._logger.warning("A statement didn't fit in %d output tokens", call.max_tokens)
        return Reply(_text_of(body), _usage(body), trace)

    async def guess_merchants(
        self, call: AiCall, system: str, descriptors: list[str], categories: list[str]
    ) -> Reply[list[MerchantGuess]]:
        """One structured guess per descriptor."""
        request = self._body(call, system, descriptors_message(descriptors))
        request["response_format"] = _guess_format(categories)
        body, trace = await self._ask(call, request)
        try:
            data = json.loads(_text_of(body))
            guesses = [MerchantGuess(**item) for item in data["guesses"]]
        except (ValueError, KeyError, TypeError) as error:
            raise StatementUnreadable("the merchant guesses weren't valid JSON") from error
        return Reply(guesses, _usage(body), trace)

    async def assist(
        self, call: AiCall, system: str, turns: list[ChatTurn], schema: dict[str, Any]
    ) -> Reply[dict[str, Any]]:
        """The import assistant's next answer, as strict JSON."""
        request = {
            "model": call.model,
            "max_tokens": call.max_tokens,
            "temperature": 0,
            "messages": [{"role": "system", "content": system}]
            + [
                {"role": "user" if t.role == "person" else "assistant", "content": t.text}
                for t in turns
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "assistant_answer", "strict": True, "schema": schema},
            },
        }
        body, trace = await self._ask(call, request)
        try:
            answer = json.loads(_text_of(body))
        except ValueError as error:
            raise AiAnswerUnreadable("the assistant's answer wasn't JSON") from error
        if not isinstance(answer, dict):
            raise AiAnswerUnreadable("the assistant's answer wasn't an object")
        return Reply(answer, _usage(body), trace)
