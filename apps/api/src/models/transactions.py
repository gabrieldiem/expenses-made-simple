"""Purchases."""

from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, model_validator

from models.common import CurrencyCode, Month, Trust


class MerchantRef(BaseModel):
    """The merchant a purchase belongs to."""

    id: str
    name: str
    status: str
    confidence: int
    emoji: str | None
    logo_version: int | None


class TransactionResponse(BaseModel):
    # pylint: disable=too-many-instance-attributes
    """A purchase. `amount_minor` is in its own currency; `value` in the list's currency (null
    without an exchange rate)."""

    id: str
    occurred_on: date
    amount_minor: int
    currency: str
    value: int | None
    merchant: MerchantRef
    # The statement line it came from; null when typed in by hand.
    descriptor: str | None
    category: str
    trust: Trust
    payment_method_id: str | None
    note: str
    source: str


class TransactionListResponse(BaseModel):
    """One month of purchases (`month` null: every month), newest first."""

    month: Month | None
    currency: str
    total: int
    items: list[TransactionResponse]


Note = Annotated[str, StringConstraints(max_length=200)]
MerchantName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class NewTransactionRequest(BaseModel):
    """A purchase typed in by hand: give either `merchant_id` or `merchant_name`."""

    occurred_on: date
    amount_minor: int = Field(gt=0)
    currency: CurrencyCode
    category: str
    merchant_id: str | None = None
    merchant_name: MerchantName | None = None
    payment_method_id: str | None = None
    note: Note = ""

    @model_validator(mode="after")
    def _one_merchant(self) -> "NewTransactionRequest":
        if (self.merchant_id is None) == (self.merchant_name is None):
            raise ValueError("give exactly one of merchant_id and merchant_name")
        return self


class PatchTransactionRequest(BaseModel):
    """Fields to change. `payment_method_id: null` removes it; leaving it out keeps it."""

    occurred_on: date | None = None
    amount_minor: int | None = Field(default=None, gt=0)
    currency: CurrencyCode | None = None
    category: str | None = None
    payment_method_id: str | None = None
    note: Note | None = None


TransactionIds = Annotated[list[str], Field(min_length=1, max_length=5000)]


class BulkChangeRequest(BaseModel):
    """Set the same thing on many purchases: a category, a payment method (null removes it),
    or both. Leave a field out to keep each purchase's own."""

    ids: TransactionIds
    category: str | None = None
    payment_method_id: str | None = None

    @model_validator(mode="after")
    def _something(self) -> "BulkChangeRequest":
        if self.category is None and "payment_method_id" not in self.model_fields_set:
            raise ValueError("give a category, a payment_method_id, or both")
        return self


class BulkDeleteRequest(BaseModel):
    """The purchases to delete."""

    ids: TransactionIds


class BulkResponse(BaseModel):
    """How many purchases changed or went."""

    count: int
