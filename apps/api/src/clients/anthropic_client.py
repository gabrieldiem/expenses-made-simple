"""The AiGateway over the Messages API (official Anthropic SDK): Anthropic's own; the same API as
Amazon Bedrock serves it (`base_url` set to Bedrock's endpoint, a Bedrock API key as the bearer
token); or Claude on Google Cloud (`vertex`, signed in with Google's Application Default
Credentials). On Bedrock and Google Cloud, the cloud runs the model.

Only features eligible for Zero Data Retention are used: plain Messages requests with the
statement inline (never the Files API, Message Batches or message threads), and structured
outputs, whose only cached part is the JSON schema (category ids, nothing personal). Nothing
sent or received is logged: the SDK's and the HTTP client's loggers are pinned to ERROR
(initializers.py), and errors are logged by type and status only.
"""

import base64
import json
import time
from collections.abc import Awaitable, Callable
from logging import Logger
from typing import Any, TypeVar

from dataclasses import dataclass, field

import anthropic
import httpx2
import google.auth
from google.auth.exceptions import DefaultCredentialsError, GoogleAuthError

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
T = TypeVar("T")


def _source_block(source: Document | str) -> dict[str, Any]:
    """Text pulled out of a statement goes as a plain-text document; files go inline, base64."""
    if isinstance(source, str):
        return {
            "type": "document",
            "source": {"type": "text", "media_type": "text/plain", "data": source},
        }
    data = base64.standard_b64encode(source.data).decode("ascii")
    kind = "document" if source.media_type == "application/pdf" else "image"
    return {
        "type": kind,
        "source": {"type": "base64", "media_type": source.media_type, "data": data},
    }


def _text_of(message: Any) -> str:
    if message.stop_reason == "refusal":
        raise AiRefused(str(getattr(message.stop_details, "category", None)))
    return "".join(block.text for block in message.content if block.type == "text")


def _usage(message: Any) -> Usage:
    usage = message.usage
    cached = (getattr(usage, "cache_read_input_tokens", 0) or 0) + (
        getattr(usage, "cache_creation_input_tokens", 0) or 0
    )
    return Usage(input_tokens=usage.input_tokens + cached, output_tokens=usage.output_tokens)


# What came back, the body that was sent, and how long it took in milliseconds.
_Sent = tuple[Any, dict[str, Any], int]


def _trace(sent: _Sent) -> Trace:
    """The request and the raw answer, for the nerd view."""
    message, body, duration_ms = sent
    usage = message.usage
    return Trace(
        request=redacted(body),
        response="".join(block.text for block in message.content if block.type == "text"),
        stop_reason=str(message.stop_reason or ""),
        request_id=str(getattr(message, "_request_id", None) or message.id),
        model=str(message.model),
        cached_tokens=(getattr(usage, "cache_read_input_tokens", 0) or 0)
        + (getattr(usage, "cache_creation_input_tokens", 0) or 0),
        duration_ms=duration_ms,
    )


_CHECK_PROMPT = "Reply with OK."


_GOOGLE_SCOPES = ["https://www.googleapis.com/auth/cloud-platform"]


@dataclass(frozen=True, slots=True)
class VertexTarget:
    """Where Claude runs on Google Cloud, and the credentials JSON to sign in with (from
    GOOGLE_CREDENTIALS_JSON, never from files on the machine). `access_token` is for tests."""

    project_id: str
    region: str
    credentials: dict[str, Any] | None = field(default=None, repr=False)
    access_token: str | None = field(default=None, repr=False)


class AnthropicGateway:
    """Implements AiGateway. One SDK client per request, since each person brings their own key.
    `base_url` points it at another host of the Messages API (Bedrock); `vertex` at Claude on
    Google Cloud. `transport` and `max_retries` let tests replace the network."""

    def __init__(
        self,
        logger: Logger,
        base_url: str | None = None,
        transport: httpx2.AsyncBaseTransport | None = None,
        max_retries: int = 2,
        vertex: VertexTarget | None = None,
        retention: BedrockRetentionGuard | None = None,
    ) -> None:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        self._logger = logger
        self._retention = retention
        self._base_url = base_url
        self._transport = transport
        self._max_retries = max_retries
        self._vertex = vertex
        self._google: Any = None

    def _google_credentials(self) -> Any:
        """Built once and reused, so its access token is refreshed only when it expires. Without
        a credentials JSON there's nothing to sign in with: never the machine's own files."""
        assert self._vertex is not None
        if self._vertex.access_token is not None:
            return None
        if self._google is None:
            if not self._vertex.credentials:
                raise DefaultCredentialsError("GOOGLE_CREDENTIALS_JSON isn't set")
            self._google, _ = google.auth.load_credentials_from_dict(
                self._vertex.credentials, scopes=_GOOGLE_SCOPES
            )
        return self._google

    def _client(self, call: AiCall) -> Any:
        http_client = httpx2.AsyncClient(transport=self._transport) if self._transport else None
        if self._vertex is not None:
            return anthropic.AsyncAnthropicVertex(
                project_id=self._vertex.project_id,
                region=self._vertex.region,
                access_token=self._vertex.access_token,
                credentials=self._google_credentials(),
                timeout=_TIMEOUT_SECONDS,
                max_retries=self._max_retries,
                http_client=http_client,
            )
        return anthropic.AsyncAnthropic(
            api_key=call.api_key,
            base_url=self._base_url,
            timeout=_TIMEOUT_SECONDS,
            max_retries=self._max_retries,
            http_client=http_client,
        )

    async def _ensure_no_retention(self, call: AiCall) -> None:
        if self._retention is not None:
            await self._retention.ensure_none(call.api_key, call.model)

    async def _guarded(self, request: Callable[[], Awaitable[T]]) -> T:
        """Run a request, turning the SDK's typed errors into domain errors. Most specific first.
        Logs carry the error's type and status only, never its message (it can quote input)."""
        try:
            return await request()
        except GoogleAuthError as error:
            # No Google credentials on the server, or they expired: like a rejected key.
            raise AiKeyRejected(type(error).__name__) from error
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as error:
            raise AiKeyRejected(type(error).__name__) from error
        except anthropic.NotFoundError as error:
            raise AiKeyRejected("model not available to this key") from error
        except (anthropic.RateLimitError, anthropic.PaymentRequiredError) as error:
            raise AiBusy(type(error).__name__) from error
        except (anthropic.BadRequestError, anthropic.RequestTooLargeError) as error:
            self._logger.warning("The AI provider rejected a request (%s)", error.status_code)
            raise AiRequestRejected(type(error).__name__) from error
        except anthropic.APIStatusError as error:
            raise AiUnavailable(f"status {error.status_code}") from error
        except anthropic.APIConnectionError as error:
            raise AiUnavailable(type(error).__name__) from error

    async def _create(
        self,
        call: AiCall,
        system: str,
        messages: list[Any],
        output_format: dict[str, Any] | None = None,
    ) -> _Sent:
        body: dict[str, Any] = {
            "model": call.model,
            "max_tokens": call.max_tokens,
            "system": system,
            "messages": messages,
            "output_config": {"effort": call.effort, **(output_format or {})},
        }
        started = time.perf_counter()
        async with self._client(call) as client:
            message = await client.messages.create(**body)
        return message, body, int((time.perf_counter() - started) * 1000)

    async def check(self, call: AiCall) -> None:
        """Whether the key can use the model, without sending any of the person's data. Anthropic
        looks the model up (no tokens spent); Bedrock and Google Cloud have no Models API, so they
        get a one-line message instead (a few tokens)."""

        async def _retrieve() -> None:
            async with self._client(call) as client:
                if self._base_url is None and self._vertex is None:
                    await client.models.retrieve(call.model)
                    return
                await client.messages.create(
                    model=call.model,
                    max_tokens=16,
                    messages=[{"role": "user", "content": _CHECK_PROMPT}],
                )

        await self._ensure_no_retention(call)
        await self._guarded(_retrieve)

    async def read_statement(self, call: AiCall, source: Document | str, system: str) -> Reply[str]:
        """The statement as a markdown table, exactly as the model wrote it."""
        await self._ensure_no_retention(call)
        content = [_source_block(source), {"type": "text", "text": _READ_INSTRUCTION}]
        sent = await self._guarded(
            lambda: self._create(call, system, [{"role": "user", "content": content}])
        )
        message = sent[0]
        if message.stop_reason == "max_tokens":
            self._logger.warning("A statement didn't fit in %d output tokens", call.max_tokens)
        return Reply(_text_of(message), _usage(message), _trace(sent))

    async def guess_merchants(
        self, call: AiCall, system: str, descriptors: list[str], categories: list[str]
    ) -> Reply[list[MerchantGuess]]:
        """One structured guess per descriptor."""
        await self._ensure_no_retention(call)
        output_format = {
            "format": {"type": "json_schema", "schema": merchant_guess_schema(categories)}
        }
        sent = await self._guarded(
            lambda: self._create(
                call,
                system,
                [{"role": "user", "content": descriptors_message(descriptors)}],
                output_format,
            )
        )
        message = sent[0]
        try:
            data = json.loads(_text_of(message))
            guesses = [MerchantGuess(**item) for item in data["guesses"]]
        except (ValueError, KeyError, TypeError) as error:
            raise StatementUnreadable("the merchant guesses weren't valid JSON") from error
        return Reply(guesses, _usage(message), _trace(sent))

    async def assist(
        self, call: AiCall, system: str, turns: list[ChatTurn], schema: dict[str, Any]
    ) -> Reply[dict[str, Any]]:
        """The import assistant's next answer, as structured output."""
        await self._ensure_no_retention(call)
        messages = [
            {"role": "user" if t.role == "person" else "assistant", "content": t.text}
            for t in turns
        ]
        output_format = {"format": {"type": "json_schema", "schema": schema}}
        sent = await self._guarded(lambda: self._create(call, system, messages, output_format))
        message = sent[0]
        try:
            answer = json.loads(_text_of(message))
        except ValueError as error:
            raise AiAnswerUnreadable("the assistant's answer wasn't JSON") from error
        if not isinstance(answer, dict):
            raise AiAnswerUnreadable("the assistant's answer wasn't an object")
        return Reply(answer, _usage(message), _trace(sent))
