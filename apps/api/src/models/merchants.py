"""Merchant memory."""

from typing import Annotated

from pydantic import BaseModel, StringConstraints

from models.common import Trust

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class DescriptorResponse(BaseModel):
    """One way the bank printed this merchant."""

    id: str
    descriptor: str


class MerchantResponse(BaseModel):
    # pylint: disable=too-many-instance-attributes
    """A merchant, its descriptors, how sure the AI was, and what it adds up to in the main
    currency. The logo is at /merchants/{id}/logo?v={logo_version}."""

    id: str
    name: str
    category: str
    status: str
    confidence: int
    reason: str
    emoji: str | None
    logo_version: int | None
    descriptors: list[DescriptorResponse]
    purchases: int
    total: int
    trust: Trust
    needs_review: bool


class MemoryResponse(BaseModel):
    """The review queue and every merchant."""

    currency: str
    ask_below: int
    review: list[MerchantResponse]
    known: list[MerchantResponse]


class ConfirmMerchantRequest(BaseModel):
    """What it is and where it goes."""

    name: Name
    category: str


class PatchMerchantRequest(BaseModel):
    """Fields to change. `emoji: null` removes it; leaving it out keeps it."""

    name: Name | None = None
    category: str | None = None
    emoji: Annotated[str, StringConstraints(max_length=16)] | None = None


class MergeMerchantRequest(BaseModel):
    """The merchant this one becomes part of."""

    into: str


class ConfirmMerchantResponse(BaseModel):
    """The merchant after the change."""

    merchant: MerchantResponse
