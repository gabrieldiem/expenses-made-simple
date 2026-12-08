"""Statement imports. They live in the server's memory until added or discarded."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints


class InstallmentResponse(BaseModel):
    """The `number`th of `count` installments, how many are `left` after it, and roughly what
    the whole purchase comes to (`total_minor`: this installment times `count`)."""

    number: int
    count: int
    left: int
    total_minor: int


class ImportRowResponse(BaseModel):
    # pylint: disable=too-many-instance-attributes
    """A purchase read off the statement. `match`: memory, pattern, name, ai, unknown or
    duplicate."""

    index: int
    occurred_on: date
    descriptor: str
    currency: str
    amount_minor: int
    match: Literal["memory", "pattern", "name", "ai", "unknown", "duplicate"]
    merchant_id: str | None
    name: str
    category: str
    confidence: int
    reason: str
    kind: Literal["purchase", "installment"]
    installment: InstallmentResponse | None


class ImportUsageResponse(BaseModel):
    """What reading this import cost."""

    input_tokens: int
    output_tokens: int
    cost_usd: str


class ImportResponse(BaseModel):
    # pylint: disable=too-many-instance-attributes
    """An import. `status`: reading, matching, ready, added, failed. `how`: table (read on the
    server, no AI), text (its text went to the model) or vision (its pages did)."""

    id: str
    file_name: str
    media_type: str
    size_bytes: int
    status: Literal["reading", "matching", "ready", "added", "failed"]
    error_code: str | None
    notice: str | None
    how: Literal["table", "text", "vision"] | None
    model: str
    markdown: str
    rows: list[ImportRowResponse]
    skipped: dict[str, int]
    added_count: int
    usage: ImportUsageResponse
    created_at: datetime
    finished_at: datetime | None


class ImportSummaryResponse(BaseModel):
    """An import in the list of recent ones."""

    id: str
    file_name: str
    status: str
    rows: int
    added_count: int
    created_at: datetime


class AddImportRequest(BaseModel):
    """Rows to leave out, what paid for the rest, and categories picked for rows (by index)."""

    skip: list[int] = []
    payment_method_id: str | None = None
    categories: dict[int, str] = {}


Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class RecategorizeRequest(BaseModel):
    """What's off with the guesses, in the person's words; `remember` keeps it as a rule."""

    note: Note
    remember: bool = Field(default=False)


class AddImportResponse(BaseModel):
    """How many purchases were added."""

    added: int
