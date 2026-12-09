"""The backoffice: what the AI cost across the whole server, by month, person, key, model and
job. Only for the emails in ADMIN_EMAILS; it sees costs and emails, never what was sent."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

from db.repositories.ai_usage_repository import AiUsageRepository
from db.repositories.user_repository import UserRepository
from db.tables.ai_usage import AiUsage
from services.money import month_start, shift_month
from services.usage_service import UsageTotals


@dataclass(slots=True)
class Spender:
    # pylint: disable=too-many-instance-attributes
    """One person or one key, and what went through it. For a key, `id` is its fingerprint
    ("" for calls from before keys were told apart) and `label` its last four characters."""

    id: str
    label: str
    source: str
    totals: UsageTotals = field(default_factory=UsageTotals)
    this_month: UsageTotals = field(default_factory=UsageTotals)
    users: set[uuid.UUID] = field(default_factory=set)
    last_call: datetime | None = None

    def add(self, row: AiUsage, current: bool) -> None:
        """Count one call; rows come oldest first, so the last one seen is the latest."""
        self.totals.add(row)
        if current:
            self.this_month.add(row)
        self.users.add(row.user_id)
        self.last_call = row.created_at


@dataclass(frozen=True, slots=True)
class AdminMonth:
    """One month of the history, in all and per job."""

    month: date
    totals: UsageTotals
    by_job: dict[str, UsageTotals]


@dataclass(frozen=True, slots=True)
class RecentCall:
    """One call, newest first in the list."""

    row: AiUsage
    email: str


@dataclass(slots=True)
class AppUsage:
    # pylint: disable=too-many-instance-attributes
    """Everything the backoffice shows. Costs are US dollars at the price of the day."""

    accounts: int
    this_month: UsageTotals
    all_time: UsageTotals
    months: list[AdminMonth]
    by_job: dict[str, UsageTotals]
    by_model: dict[str, UsageTotals]
    people: list[Spender]
    keys: list[Spender]
    recent: list[RecentCall]


@dataclass(slots=True)
class _Ledger:
    """Adds calls up every way at once."""

    this_month: date
    by_month: dict[date, AdminMonth]
    totals: UsageTotals = field(default_factory=UsageTotals)
    current: UsageTotals = field(default_factory=UsageTotals)
    by_job: dict[str, UsageTotals] = field(default_factory=dict)
    by_model: dict[str, UsageTotals] = field(default_factory=dict)
    people: dict[uuid.UUID, Spender] = field(default_factory=dict)
    keys: dict[tuple[str, str], Spender] = field(default_factory=dict)

    def add(self, row: AiUsage, email: str, month: date) -> None:
        """Count one call in every total it belongs to."""
        now = month == self.this_month
        self.totals.add(row)
        if now:
            self.current.add(row)
        if month in self.by_month:
            self.by_month[month].totals.add(row)
            self.by_month[month].by_job.setdefault(row.job, UsageTotals()).add(row)
        self.by_job.setdefault(row.job, UsageTotals()).add(row)
        self.by_model.setdefault(row.model, UsageTotals()).add(row)
        person = Spender(str(row.user_id), email, "")
        self.people.setdefault(row.user_id, person).add(row, now)
        key = Spender(row.key_id or "", row.key_hint or "", row.key_source)
        self.keys.setdefault((row.key_id or "", row.key_source), key).add(row, now)


def _by_cost(spenders: list[Spender]) -> list[Spender]:
    return sorted(spenders, key=lambda s: (s.totals.cost_usd, s.totals.calls), reverse=True)


class AdminService:
    """Reads `ai_usage` for the whole server."""

    def __init__(
        self,
        repositories: tuple[AiUsageRepository, UserRepository],
        now: Callable[[], datetime],
        time_zone: str,
    ) -> None:
        self._usage, self._users = repositories
        self._now = now
        self._zone = ZoneInfo(time_zone)

    async def usage(self, months: int = 12, recent: int = 50) -> AppUsage:
        """Totals this month and all time, the last `months` months, every person and key by
        cost, and the latest `recent` calls."""
        rows = await self._usage.everyone()
        this_month = month_start(self._now().astimezone(self._zone).date())
        history = [shift_month(this_month, -k) for k in range(months - 1, -1, -1)]
        ledger = _Ledger(this_month, {m: AdminMonth(m, UsageTotals(), {}) for m in history})
        for row, email in rows:
            ledger.add(row, email, month_start(row.created_at.astimezone(self._zone).date()))
        return AppUsage(
            accounts=await self._users.count(),
            this_month=ledger.current,
            all_time=ledger.totals,
            months=list(ledger.by_month.values()),
            by_job=ledger.by_job,
            by_model=ledger.by_model,
            people=_by_cost(list(ledger.people.values())),
            keys=_by_cost(list(ledger.keys.values())),
            recent=[RecentCall(row, email) for row, email in reversed(rows[-recent:])],
        )
