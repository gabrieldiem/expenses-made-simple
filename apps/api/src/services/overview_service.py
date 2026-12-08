"""The overview: one month, in one currency, with everything its charts and tiles need."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from db.repositories.exchange_rate_repository import ExchangeRateRepository
from db.repositories.payment_method_repository import PaymentMethodRepository
from db.repositories.transaction_repository import TransactionRepository
from db.tables.merchant import Merchant
from db.tables.transaction import Transaction
from db.tables.user import User
from services import overview_rules as rules
from services.catalog import category_ids, is_own
from services.conversion import converted
from services.errors import InvalidMonth, UnknownCurrency
from services.money import RateTable, month_start, shift_month
from services.overview_types import (
    Insight,
    MonthCategories,
    Overview,
    RecurringCharge,
    Slice,
    Spend,
)
from services.recurring import Charge, Recurring, RecurringRule, find_recurring
from services.spending import category_of, trust_of


@dataclass(frozen=True, slots=True)
class OverviewTuning:
    """settings.json → overview and recurring."""

    months: int
    top_merchants: int
    recurring: RecurringRule


@dataclass(frozen=True, slots=True)
class _Window:
    """The data an overview is computed from."""

    spends: list[Spend]
    rates: RateTable
    recurring: list[Recurring]
    merchants: dict
    currencies: set[str]


class OverviewService:
    """Reads a person's purchases once and hands them to overview_rules."""

    def __init__(
        self,
        repositories: tuple[TransactionRepository, ExchangeRateRepository, PaymentMethodRepository],
        currencies: tuple[str, ...],
        tuning: OverviewTuning,
        today: Callable[[], date],
    ) -> None:
        self._transactions, self._rates, self._methods = repositories
        self._currencies = currencies
        self._tuning = tuning
        self._today = today

    async def overview(self, user: User, month: date, currency: str, ask_below: int) -> Overview:
        """Everything for one month."""
        today = self._today()
        if currency not in self._currencies:
            raise UnknownCurrency(currency)
        month = month_start(month)
        if month > month_start(today):
            raise InvalidMonth(month.isoformat())
        months = await self._months(user, today)
        start = min(months[0], shift_month(month, -1))
        window = await self._window(user, start, today, currency, ask_below)
        return await self._assemble(user, month, currency, months, window)

    async def _months(self, user: User, today: date) -> list[date]:
        this_month = month_start(today)
        first = await self._transactions.first_day(user.id)
        oldest = shift_month(this_month, 1 - 12)
        start = max(month_start(first), oldest) if first else this_month
        start = min(start, shift_month(this_month, 1 - self._tuning.months))
        out, cursor = [], start
        while cursor <= this_month:
            out.append(cursor)
            cursor = shift_month(cursor, 1)
        return out

    async def _window(
        self, user: User, start: date, today: date, currency: str, ask_below: int
    ) -> _Window:
        pairs = await self._transactions.between(user.id, start, today)
        rates = await self._rates.table_for(user.id)
        charges = [
            Charge(t.merchant_id, t.occurred_on, t.amount_minor, t.currency) for t, _ in pairs
        ]
        recurring = find_recurring(charges, today, self._tuning.recurring)
        recurring_ids = {r.merchant_id for r in recurring}
        spends = [
            _spend(t, m, converted(t, currency, rates), ask_below, t.merchant_id in recurring_ids)
            for t, m in pairs
            if converted(t, currency, rates) is not None
        ]
        return _Window(
            spends=spends,
            rates=rates,
            recurring=recurring,
            merchants={m.id: m for _, m in pairs},
            currencies={t.currency for t, _ in pairs},
        )

    async def _assemble(
        self, user: User, month: date, currency: str, months: list[date], window: _Window
    ) -> Overview:
        # pylint: disable=too-many-locals
        today = self._today()
        counted = rules.days_counted(month, today)
        in_progress = month_start(today) == month
        this = rules.in_month(window.spends, month)
        previous_month = shift_month(month, -1) if shift_month(month, -1) >= months[0] else None
        before = rules.in_month(window.spends, previous_month, counted) if previous_month else []
        shares = rules.category_shares(this, before)
        looks = {mid: (m.emoji, m.logo_version) for mid, m in window.merchants.items()}
        top, others = rules.top_merchants(this, self._tuning.top_merchants, looks)
        recurring = self._recurring(window, currency, month)
        due = sum(r.value or 0 for r in recurring if month_start(r.next_on) == month)
        return Overview(
            month=month,
            currency=currency,
            today=today,
            months=months,
            in_progress=in_progress,
            days_counted=counted,
            days_in_month=rules.days_in(month),
            total=rules.total(this),
            previous_month=previous_month,
            previous_total=rules.total(before) if previous_month else None,
            rates={
                c: r
                for c in sorted(window.currencies | {currency})
                if (r := window.rates.rate(c, month)) is not None
            },
            missing_rates=window.rates.missing(window.currencies | {currency}),
            cumulative=rules.cumulative(this, counted),
            previous_cumulative=(
                rules.cumulative(
                    rules.in_month(window.spends, previous_month), rules.days_in(previous_month)
                )
                if previous_month
                else []
            ),
            tiles=[
                rules.month_tiles(m, rules.in_month(window.spends, m), today)
                for m in months[-self._tuning.months :]
            ],
            largest=rules.largest(this),
            charged_in=self._charged_in(this),
            categories=shares,
            payment_methods=await self._by_method(user, this),
            fixed=rules.slices(
                rules.group(this, lambda s: "recurring" if s.recurring else "everyday"),
                ["recurring", "everyday"],
            ),
            trust=rules.slices(rules.group(this, lambda s: s.trust), ["you", "ai", "review"]),
            history=self._history(window.spends, months, today),
            days=rules.calendar_days(window.spends, months[0], today),
            top_merchants=top,
            others=others,
            weekdays=rules.weekdays(this, month, today),
            recurring=recurring,
            insights=self._insights(this, shares, previous_month, in_progress, counted, month, due),
        )

    def _charged_in(self, this: list[Spend]) -> list[Slice]:
        """What was charged in each currency: converted, and in its own currency."""
        grouped = rules.group(this, lambda s: s.currency)
        originals: dict[str, int] = {}
        for spend in this:
            originals[spend.currency] = originals.get(spend.currency, 0) + spend.amount_minor
        return [
            Slice(key=c, value=v, count=n, original=originals[c])
            for c, (v, n) in sorted(grouped.items(), key=lambda item: -item[1][0])
        ]

    async def _by_method(self, user: User, this: list[Spend]) -> list[Slice]:
        names = {str(m.id): m.name for m in await self._methods.list_for(user.id)}
        grouped = rules.group(
            this, lambda s: str(s.payment_method_id) if s.payment_method_id else "none"
        )
        return [
            Slice(key=k, value=v, count=c, label=names.get(k))
            for k, (v, c) in sorted(grouped.items(), key=lambda item: -item[1][0])
        ]

    def _history(
        self, spends: list[Spend], months: list[date], today: date
    ) -> list[MonthCategories]:
        out = []
        for month in months[-self._tuning.months :]:
            own = rules.in_month(spends, month)
            grouped = rules.group(own, lambda s: s.category)
            out.append(
                MonthCategories(
                    month=month,
                    total=rules.total(own),
                    in_progress=month_start(today) == month,
                    by_category={k: v for k, (v, _) in grouped.items()},
                )
            )
        return out

    def _recurring(self, window: _Window, currency: str, month: date) -> list[RecurringCharge]:
        out = []
        for item in window.recurring:
            merchant: Merchant = window.merchants[item.merchant_id]
            out.append(
                RecurringCharge(
                    merchant_id=item.merchant_id,
                    name=merchant.name,
                    category=(
                        merchant.category
                        if merchant.category in category_ids() or is_own(merchant.category)
                        else "unsorted"
                    ),
                    day_of_month=item.day_of_month,
                    amount_minor=item.last_amount_minor,
                    currency=item.currency,
                    value=window.rates.convert(
                        item.last_amount_minor, item.currency, currency, month
                    ),
                    next_on=item.next_on,
                    emoji=merchant.emoji,
                    logo_version=merchant.logo_version,
                )
            )
        return out

    @staticmethod
    def _insights(
        this: list[Spend],
        shares,
        previous_month: date | None,
        in_progress: bool,
        counted: int,
        month: date,
        due: int,
    ) -> list[Insight]:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        third = (
            rules.pace_insight(this, counted, rules.days_in(month), due)
            if in_progress
            else rules.busiest_day_insight(this)
        )
        found = [rules.mover_insight(shares, previous_month), rules.unsorted_insight(this)]
        return found + ([third] if third else [])


def _spend(
    transaction: Transaction, merchant: Merchant, value: int | None, ask_below: int, recurring: bool
) -> Spend:
    return Spend(
        id=transaction.id,
        occurred_on=transaction.occurred_on,
        value=value or 0,
        amount_minor=transaction.amount_minor,
        currency=transaction.currency,
        merchant_id=merchant.id,
        merchant_name=merchant.name,
        category=category_of(transaction, merchant),
        payment_method_id=transaction.payment_method_id,
        trust="you" if transaction.source == "manual" else trust_of(merchant, ask_below),
        recurring=recurring,
    )
