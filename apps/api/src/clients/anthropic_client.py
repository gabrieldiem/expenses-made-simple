"""The AiGateway over Anthropic's Messages API (official SDK)."""

import base64
import json
from collections.abc import Awaitable, Callable
from logging import Logger
from typing import Any, TypeVar

import anthropic
import httpx2

from services.ai_types import AiCall, Document, MerchantGuess
from services.errors import (
    AiBusy,
    AiKeyRejected,
    AiRefused,
    AiRequestRejected,
    AiUnavailable,
    StatementUnreadable,
)
from services.prompts import descriptors_message

_TIMEOUT_SECONDS = 180.0
_FALLBACK_BETA = "server-side-fallback-2026-07-01"
_READ_INSTRUCTION = "Copy every purchase on this statement into the table."
T = TypeVar("T")


def _document_block(document: Document) -> dict[str, Any]:
    data = base64.standard_b64encode(document.data).decode("ascii")
    kind = "document" if document.media_type == "application/pdf" else "image"
    return {
        "type": kind,
        "source": {"type": "base64", "media_type": document.media_type, "data": data},
    }


def _guess_schema(categories: list[str]) -> dict[str, Any]:
    guess = {
        "type": "object",
        "properties": {
            "descriptor": {"type": "string"},
            "merchant": {"type": "string"},
            "category": {"type": "string", "enum": categories},
            "confidence": {"type": "integer"},
            "reason": {"type": "string"},
        },
        "required": ["descriptor", "merchant", "category", "confidence", "reason"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"guesses": {"type": "array", "items": guess}},
        "required": ["guesses"],
        "additionalProperties": False,
    }


def _text_of(message: Any) -> str:
    if message.stop_reason == "refusal":
        raise AiRefused(str(getattr(message.stop_details, "category", None)))
    return "".join(block.text for block in message.content if block.type == "text")


class AnthropicGateway:
    """Implements AiGateway. One SDK client per request, since each person brings their own key.
    `transport` and `max_retries` let tests replace the network."""

    def __init__(
        self,
        logger: Logger,
        transport: httpx2.AsyncBaseTransport | None = None,
        max_retries: int = 2,
    ) -> None:
        self._logger = logger
        self._transport = transport
        self._max_retries = max_retries

    def _client(self, call: AiCall) -> anthropic.AsyncAnthropic:
        http_client = httpx2.AsyncClient(transport=self._transport) if self._transport else None
        return anthropic.AsyncAnthropic(
            api_key=call.api_key,
            timeout=_TIMEOUT_SECONDS,
            max_retries=self._max_retries,
            http_client=http_client,
        )

    async def _guarded(self, request: Callable[[], Awaitable[T]]) -> T:
        """Run a request, turning the SDK's typed errors into domain errors. Most specific first."""
        try:
            return await request()
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as error:
            raise AiKeyRejected(type(error).__name__) from error
        except anthropic.NotFoundError as error:
            raise AiKeyRejected("model not available to this key") from error
        except (anthropic.RateLimitError, anthropic.PaymentRequiredError) as error:
            raise AiBusy(type(error).__name__) from error
        except (anthropic.BadRequestError, anthropic.RequestTooLargeError) as error:
            self._logger.warning("The AI provider rejected a request: %s", error.message)
            raise AiRequestRejected(type(error).__name__) from error
        except anthropic.APIStatusError as error:
            raise AiUnavailable(f"status {error.status_code}") from error
        except anthropic.APIConnectionError as error:
            raise AiUnavailable(type(error).__name__) from error

    async def _create(self, call: AiCall, **params: Any) -> Any:
        client = self._client(call)
        common = {
            "model": call.model,
            "max_tokens": call.max_tokens,
            "output_config": {"effort": call.effort, **params.pop("output_config", {})},
            **params,
        }
        async with client:
            if call.fallbacks:
                # Sonnet and Opus can decline for policy reasons; the server retries on its
                # default fallback model instead of failing the import.
                return await client.beta.messages.create(
                    betas=[_FALLBACK_BETA], fallbacks="default", **common
                )
            return await client.messages.create(**common)

    async def check(self, call: AiCall) -> None:
        """Look the model up with the key: no tokens spent."""

        async def _retrieve() -> None:
            async with self._client(call) as client:
                await client.models.retrieve(call.model)

        await self._guarded(_retrieve)

    async def read_statement(self, call: AiCall, document: Document, system: str) -> str:
        """The statement as a markdown table, exactly as the model wrote it."""
        content = [_document_block(document), {"type": "text", "text": _READ_INSTRUCTION}]
        message = await self._guarded(
            lambda: self._create(
                call, system=system, messages=[{"role": "user", "content": content}]
            )
        )
        if message.stop_reason == "max_tokens":
            self._logger.warning("The statement didn't fit in %d output tokens", call.max_tokens)
        return _text_of(message)

    async def guess_merchants(
        self, call: AiCall, system: str, descriptors: list[str], categories: list[str]
    ) -> list[MerchantGuess]:
        """One structured guess per descriptor."""
        output_format = {"format": {"type": "json_schema", "schema": _guess_schema(categories)}}
        message = await self._guarded(
            lambda: self._create(
                call,
                system=system,
                output_config=output_format,
                messages=[{"role": "user", "content": descriptors_message(descriptors)}],
            )
        )
        try:
            data = json.loads(_text_of(message))
            return [MerchantGuess(**item) for item in data["guesses"]]
        except (ValueError, KeyError, TypeError) as error:
            raise StatementUnreadable("the merchant guesses weren't valid JSON") from error
