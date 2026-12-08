"""What the app asks of an AI provider, independent of which provider answers."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class AiCall:
    """How to make one kind of request: with which key and model, and how much room."""

    api_key: str
    model: str
    fallbacks: bool
    max_tokens: int
    effort: str


@dataclass(frozen=True, slots=True)
class Document:
    """An uploaded statement: a PDF or a picture."""

    data: bytes
    media_type: str


@dataclass(frozen=True, slots=True)
class MerchantGuess:
    """What the model thinks a descriptor is. `category` may be outside the catalog; the caller
    checks it."""

    descriptor: str
    merchant: str
    category: str
    confidence: int
    reason: str


class AiGateway(Protocol):
    """One AI provider. Every method raises a domain error (AiKeyRejected, AiBusy, AiUnavailable,
    AiRefused, AiRequestRejected) when the provider can't help."""

    async def check(self, call: AiCall) -> None:
        """Whether the key works with the model, without spending tokens if possible."""

    async def read_statement(self, call: AiCall, document: Document, system: str) -> str:
        """The statement copied into a markdown table."""

    async def guess_merchants(
        self, call: AiCall, system: str, descriptors: list[str], categories: list[str]
    ) -> list[MerchantGuess]:
        """One guess per descriptor (the model may skip some)."""
