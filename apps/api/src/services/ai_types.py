"""What the app asks of an AI provider, independent of which provider answers."""

from dataclasses import dataclass
from typing import Any, Generic, Protocol, TypeVar

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class AiCall:
    """How to make one kind of request: with which key and model, and how much room."""

    api_key: str
    model: str
    max_tokens: int
    effort: str


@dataclass(frozen=True, slots=True)
class Document:
    """A statement the model has to look at: a PDF or a picture."""

    data: bytes
    media_type: str


@dataclass(frozen=True, slots=True)
class Usage:
    """Tokens one request used, as the provider counted them."""

    input_tokens: int
    output_tokens: int


@dataclass(frozen=True, slots=True)
class Trace:
    # pylint: disable=too-many-instance-attributes
    """One request word for word, for the nerd view of the import it was made for: the body as
    sent (files as a placeholder, see ai_trace.redacted; never the key, which goes in a header),
    the model's raw answer and what the provider said about it. Kept in memory with the import;
    never logged or stored."""

    request: dict[str, Any]
    response: str
    stop_reason: str = ""
    request_id: str = ""
    # The model that answered, as the provider names it.
    model: str = ""
    cached_tokens: int = 0
    duration_ms: int = 0


@dataclass(frozen=True, slots=True)
class Reply(Generic[T]):
    """An answer, what it cost and, from a real provider, how it went."""

    value: T
    usage: Usage
    trace: Trace | None = None


@dataclass(frozen=True, slots=True)
class MerchantGuess:
    """What the model thinks a descriptor is. `category` may be outside the catalog; the caller
    checks it."""

    descriptor: str
    merchant: str
    category: str
    confidence: int
    reason: str


@dataclass(frozen=True, slots=True)
class ChatTurn:
    """One message of a conversation with the import assistant: from the `person`, or from
    the `assistant` (its earlier answer, as the JSON it wrote)."""

    role: str
    text: str


class AiGateway(Protocol):
    """One AI provider. Every method raises a domain error (AiKeyRejected, AiBusy, AiUnavailable,
    AiRefused, AiRequestRejected) when the provider can't help. Implementations must only use
    features eligible for Zero Data Retention, and must never log what they send or receive."""

    async def check(self, call: AiCall) -> None:
        """Whether the key works with the model, without sending any data."""

    async def read_statement(self, call: AiCall, source: Document | str, system: str) -> Reply[str]:
        """The statement (a document, or text pulled out of one) copied into a markdown table."""

    async def guess_merchants(
        self, call: AiCall, system: str, descriptors: list[str], categories: list[str]
    ) -> Reply[list[MerchantGuess]]:
        """One guess per descriptor (the model may skip some)."""

    async def assist(
        self, call: AiCall, system: str, turns: list[ChatTurn], schema: dict[str, Any]
    ) -> Reply[dict[str, Any]]:
        """The assistant's next answer to the conversation so far, as JSON matching `schema`.
        The last turn is the person's."""
