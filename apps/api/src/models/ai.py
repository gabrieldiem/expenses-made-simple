"""AI settings, prompts and rules."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from models.common import Month


class AiSettingsResponse(BaseModel):
    # pylint: disable=too-many-instance-attributes
    """Provider, the model every call uses, threshold, where the key comes from (`yours`,
    `server`, `none`) and Zero Data Retention: required, confirmed, and whether imports may run."""

    provider: str
    model: str
    ask_below: int
    key_source: Literal["yours", "server", "none"]
    key_hint: str | None
    key_unreadable: bool
    zdr_confirmed: bool
    zdr_required: bool
    zdr_ok: bool


class AiChoicesRequest(BaseModel):
    """The model (one the server's provider offers), the threshold, and whether your key's
    organization retains nothing. Anything else is refused."""

    model_config = ConfigDict(extra="forbid")
    model: Annotated[str, StringConstraints(max_length=80)] | None = None

    ask_below: int | None = Field(default=None, ge=0, le=100)
    zdr_confirmed: bool | None = None


class AiKeyRequest(BaseModel):
    """An API key. Stored encrypted and never returned."""

    api_key: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=300)]


class SegmentResponse(BaseModel):
    """A piece of a prompt; `personal` when it came from the person."""

    text: str
    personal: bool


class PromptResponse(BaseModel):
    """A prompt exactly as the model gets it, and which model gets it."""

    kind: Literal["reading", "merchant", "assistant"]
    model: str
    segments: list[SegmentResponse]
    characters: int


class RuleResponse(BaseModel):
    """A rule."""

    id: str
    text: str


class RuleRequest(BaseModel):
    """A new rule."""

    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class UsageTotalsResponse(BaseModel):
    """Tokens, US dollars and calls."""

    input_tokens: int
    output_tokens: int
    cost_usd: str
    calls: int


class UsageMonthResponse(BaseModel):
    """One month of usage."""

    month: Month
    totals: UsageTotalsResponse


class UsageResponse(BaseModel):
    """Settings → AI usage. `*_main`: the dollar cost in the main currency, in minor units
    (null without an exchange rate)."""

    model: str
    model_label: str
    input_per_mtok: str
    output_per_mtok: str
    this_month: UsageTotalsResponse
    all_time: UsageTotalsResponse
    by_job: dict[str, UsageTotalsResponse]
    by_key: dict[str, UsageTotalsResponse]
    months: list[UsageMonthResponse]
    main_currency: str
    this_month_main: int | None
    all_time_main: int | None
