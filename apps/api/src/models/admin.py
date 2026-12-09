"""The backoffice: AI spend across the whole server. Costs are US dollars as decimal text."""

from datetime import datetime

from pydantic import BaseModel

from models.ai import UsageTotalsResponse
from models.common import Month


class SpenderResponse(BaseModel):
    """One person (`label` is the email) or one key (`label` is its last four characters,
    empty for calls from before keys were told apart; `source`: yours or server)."""

    id: str
    label: str
    source: str
    people: int
    totals: UsageTotalsResponse
    this_month: UsageTotalsResponse
    last_call: datetime | None


class AdminMonthResponse(BaseModel):
    """One month: in all and per job."""

    month: Month
    totals: UsageTotalsResponse
    by_job: dict[str, UsageTotalsResponse]


class AdminCallResponse(BaseModel):
    """One AI call: who, which model and key, what for, and what it cost."""

    at: datetime
    email: str
    model: str
    job: str
    key_source: str
    key_hint: str | None
    input_tokens: int
    output_tokens: int
    cost_usd: str


class AdminUsageResponse(BaseModel):
    """Everything the backoffice shows."""

    accounts: int
    this_month: UsageTotalsResponse
    all_time: UsageTotalsResponse
    months: list[AdminMonthResponse]
    by_job: dict[str, UsageTotalsResponse]
    by_model: dict[str, UsageTotalsResponse]
    people: list[SpenderResponse]
    keys: list[SpenderResponse]
    recent: list[AdminCallResponse]
