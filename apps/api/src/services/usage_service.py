"""What the AI costs a person: every call's tokens and US dollars, summed by month and job."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from db.repositories.ai_usage_repository import AiUsageRepository
from db.repositories.exchange_rate_repository import ExchangeRateRepository
from db.tables.ai_usage import AiUsage
from db.tables.user import User
from services.ai_settings_service import AiSetup
from services.ai_types import Usage
from services.catalog import AiModel
from services.money import month_start, shift_month

JOBS = ("reading", "merchants")


@dataclass(slots=True)
class UsageTotals:
    """Tokens, dollars and calls added up."""

    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: Decimal = Decimal(0)
    calls: int = 0

    def add(self, row: AiUsage) -> None:
        """Count one call."""
        self.input_tokens += row.input_tokens
        self.output_tokens += row.output_tokens
        self.cost_usd += Decimal(row.cost_usd)
        self.calls += 1


@dataclass(frozen=True, slots=True)
class MonthUsage:
    """One month of the usage history."""

    month: date
    totals: UsageTotals


@dataclass(frozen=True, slots=True)
class UsageSummary:
    """Settings → AI usage. `*_main` is the dollar cost in the person's main currency (None
    without a rate)."""

    model: AiModel
    this_month: UsageTotals
    all_time: UsageTotals
    by_job: dict[str, UsageTotals]
    months: list[MonthUsage]
    main_currency: str
    this_month_main: int | None
    all_time_main: int | None
    by_key: dict[str, UsageTotals] = field(default_factory=dict)


class UsageService:
    """Owns `ai_usage`. Prices come from the catalog at the moment of the call."""

    def __init__(
        self,
        repositories: tuple[AiUsageRepository, ExchangeRateRepository],
        now: Callable[[], datetime],
        time_zone: str,
    ) -> None:
        self._usage, self._rates = repositories
        self._now = now
        self._zone = ZoneInfo(time_zone)

    async def record(self, user: User, job: str, setup: AiSetup, usage: Usage) -> Decimal:
        """Store one call and return what it cost in dollars, at the price of its model."""
        model = setup.model
        cost = model.prices.cost(usage.input_tokens, usage.output_tokens)
        await self._usage.add(
            AiUsage(
                user_id=user.id,
                model=model.id,
                job=job,
                key_source=setup.key_source,
                key_id=setup.key_id or None,
                key_hint=setup.key_hint or None,
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                cost_usd=cost,
            )
        )
        return cost

    async def summary(self, user: User, model: AiModel, months: int = 6) -> UsageSummary:
        """This month, all time, per job and per key, and the last `months` months."""
        rows = await self._usage.since(user.id, None)
        today = self._now().astimezone(self._zone).date()
        this_month = month_start(today)
        history = [shift_month(this_month, -k) for k in range(months - 1, -1, -1)]
        by_month = {m: UsageTotals() for m in history}
        totals, current = UsageTotals(), UsageTotals()
        by_job: dict[str, UsageTotals] = {job: UsageTotals() for job in JOBS}
        by_key: dict[str, UsageTotals] = {}
        for row in rows:
            month = month_start(row.created_at.astimezone(self._zone).date())
            totals.add(row)
            by_job.setdefault(row.job, UsageTotals()).add(row)
            by_key.setdefault(row.key_source, UsageTotals()).add(row)
            if month in by_month:
                by_month[month].add(row)
            if month == this_month:
                current.add(row)
        rates = await self._rates.table_for(user.id)

        rate = rates.rate(user.main_currency, this_month)

        def in_main(amount: Decimal) -> int | None:
            # Full precision until the end: AI costs are often fractions of a cent.
            return None if rate is None else int((amount * rate * 100).to_integral_value())

        return UsageSummary(
            model=model,
            this_month=current,
            all_time=totals,
            by_job=by_job,
            months=[MonthUsage(m, by_month[m]) for m in history],
            main_currency=user.main_currency,
            this_month_main=in_main(current.cost_usd),
            all_time_main=in_main(totals.cost_usd),
            by_key=by_key,
        )
