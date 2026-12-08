"""Merchant memory."""

from typing import Annotated

from pydantic import BaseModel, StringConstraints

from models.common import Trust


class MerchantResponse(BaseModel):
    # pylint: disable=too-many-instance-attributes
    """A merchant, how sure the AI was, and what it adds up to in the main currency."""

    id: str
    descriptor: str | None
    name: str
    category: str
    status: str
    confidence: int
    reason: str
    purchases: int
    total: int
    trust: Trust
    needs_review: bool


class MemoryResponse(BaseModel):
    """The review queue and everything memory knows."""

    currency: str
    ask_below: int
    review: list[MerchantResponse]
    known: list[MerchantResponse]


class ConfirmMerchantRequest(BaseModel):
    """What it is and where it goes."""

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    category: str


class ConfirmMerchantResponse(BaseModel):
    """The merchant, now confirmed, and how many purchases follow it."""

    merchant: MerchantResponse
