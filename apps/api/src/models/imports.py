"""Statement imports. They live in the server's memory until added or discarded."""

from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, StringConstraints


class InstallmentResponse(BaseModel):
    """The `number`th of `count` installments, how many are `left` after it, and roughly what
    the whole purchase comes to (`total_minor`: this installment times `count`)."""

    number: int
    count: int
    left: int
    total_minor: int


class ImportRowResponse(BaseModel):
    # pylint: disable=too-many-instance-attributes
    """A purchase read off the statement. `match`: memory, pattern, name, ai, unknown,
    duplicate, or edited (the person said which merchant it is). `included`: whether it goes in
    when the import is added."""

    index: int
    occurred_on: date
    descriptor: str
    currency: str
    amount_minor: int
    match: Literal["memory", "pattern", "name", "ai", "unknown", "duplicate", "edited"]
    merchant_id: str | None
    name: str
    category: str
    confidence: int
    reason: str
    kind: Literal["purchase", "installment"]
    installment: InstallmentResponse | None
    included: bool
    note: str


class ActionResponse(BaseModel):
    """A change the assistant proposes. `type`: set_category, set_merchant, leave_out,
    put_back, add_note, use_payment_method, new_payment_method, new_category or add_rule.
    `value`: a category id or new:<name>, a merchant name, a note, a payment method id or
    new:<name>, a new name, or a rule; `detail`: card, account or cash for a new payment method.
    `why` is the assistant's, in the person's language. `state`: proposed, applied, skipped or
    failed."""

    id: str
    type: str
    rows: list[int]
    value: str
    detail: str
    why: str
    state: Literal["proposed", "applied", "skipped", "failed"]


class QuestionResponse(BaseModel):
    """Something the assistant asks, with options to answer with."""

    id: str
    text: str
    options: list[str]


class ProposalResponse(BaseModel):
    """What one answer proposes. `state`: open, or answered once applied or dismissed."""

    id: str
    state: Literal["open", "answered"]
    actions: list[ActionResponse]
    questions: list[QuestionResponse]


class TurnResponse(BaseModel):
    """One message. The assistant's `text` is its own words, in the person's language."""

    role: Literal["person", "assistant"]
    text: str
    proposal: ProposalResponse | None


class AssistantResponse(BaseModel):
    """The conversation with the assistant on this import. `busy`: it's answering; poll.
    `notice`: a code for why its last answer didn't come."""

    busy: bool
    notice: str | None
    turns: list[TurnResponse]


class ImportUsageResponse(BaseModel):
    """What reading this import cost."""

    input_tokens: int
    output_tokens: int
    cost_usd: str


class SeenBeforeResponse(BaseModel):
    """This import may repeat one already made. `kind`: content (`lines` of its lines are on
    record already: the same statement, from this file or another) or pending (the same file,
    as `file_name`, is waiting in another import)."""

    kind: Literal["content", "pending"]
    file_name: str
    lines: int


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
    card: str
    payment_method_id: str | None
    rows: list[ImportRowResponse]
    assistant: AssistantResponse
    skipped: dict[str, int]
    added_count: int
    usage: ImportUsageResponse
    seen_before: SeenBeforeResponse | None = None
    created_at: datetime
    finished_at: datetime | None


class InferenceResponse(BaseModel):
    # pylint: disable=too-many-instance-attributes
    """One AI call made for an import, for the nerd view. `job`: reading, merchants or
    assistant. `request` is the body as sent (files as a placeholder, never the key) and
    `response` the model's raw answer; both null when the provider gave no trace. Costs are US
    dollars as decimal text."""

    job: str
    model: str
    answered_by: str | None
    effort: str
    max_tokens: int
    key_source: str
    at: datetime
    duration_ms: int | None
    input_tokens: int
    output_tokens: int
    cached_tokens: int | None
    cost_usd: str
    stop_reason: str | None
    request_id: str | None
    request: dict[str, Any] | None
    response: str | None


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


class AssistantMessageRequest(BaseModel):
    """What the person says to the assistant: a request, or the answer to its question. Empty
    asks it to take a fresh look."""

    message: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""


class ApplyProposalRequest(BaseModel):
    """The ids of the proposed actions to carry out; the rest are skipped. Empty dismisses
    the proposal."""

    actions: list[str] = []


MerchantName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class RowChangesRequest(BaseModel):
    """Changes to one line: its category, which merchant it is (remembered at once for its
    descriptor), whether it goes in, and a note to keep with the purchase."""

    category: str | None = None
    merchant_name: MerchantName | None = None
    included: bool | None = None
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None


class PaymentMethodChoiceRequest(BaseModel):
    """What paid for this import's purchases; null for nothing."""

    payment_method_id: str | None


class AddImportResponse(BaseModel):
    """How many purchases were added, and how many lines were left out because they were on
    record by then."""

    added: int
    already: int = 0
