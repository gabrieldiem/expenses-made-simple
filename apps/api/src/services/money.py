"""Money across currencies. Amounts are integers in minor units (cents); rates are per US dollar.

A purchase keeps the currency it was charged in. Totals convert at read time with the rate of
the purchase's own month, so a peso spent in July counts at July's rate even when the rate moved
since. A month without a rate uses the closest month that has one, earlier first.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal

USD = "USD"
_MAX_MINOR = 10**14


def month_start(day: date) -> date:
    """The first day of `day`'s month."""
    return day.replace(day=1)


def parse_month(value: str) -> date:
    """`2026-12` → 2026-12-01. Raises ValueError on anything else."""
    year, month = value.split("-")
    if len(year) != 4 or len(month) != 2:
        raise ValueError(value)
    return date(int(year), int(month), 1)


def format_month(month: date) -> str:
    """2026-12-01 → `2026-12`."""
    return f"{month.year:04d}-{month.month:02d}"


def shift_month(month: date, by: int) -> date:
    """The first of the month `by` months away (negative: earlier)."""
    index = month.year * 12 + month.month - 1 + by
    return date(index // 12, index % 12 + 1, 1)


def valid_amount(amount_minor: int) -> bool:
    """Above zero and below a trillion units."""
    return 0 < amount_minor < _MAX_MINOR


@dataclass(slots=True)
class RateTable:
    """Units of each currency per US dollar, by month. USD is always 1."""

    rates: dict[str, dict[date, Decimal]] = field(default_factory=dict)

    def put(self, currency: str, month: date, per_usd: Decimal) -> None:
        """Record a rate for a month."""
        self.rates.setdefault(currency, {})[month_start(month)] = per_usd

    def rate(self, currency: str, month: date) -> Decimal | None:
        """The rate for this month, else the closest earlier month, else the closest later one."""
        if currency == USD:
            return Decimal(1)
        by_month = self.rates.get(currency)
        if not by_month:
            return None
        month = month_start(month)
        if month in by_month:
            return by_month[month]
        earlier = [m for m in by_month if m < month]
        if earlier:
            return by_month[max(earlier)]
        return by_month[min(by_month)]

    def convert(self, amount_minor: int, source: str, target: str, month: date) -> int | None:
        """The amount in `target`, rounded to a whole minor unit, or None without rates."""
        if source == target:
            return amount_minor
        source_rate, target_rate = self.rate(source, month), self.rate(target, month)
        if not source_rate or not target_rate:
            return None
        converted = Decimal(amount_minor) * target_rate / source_rate
        return int(converted.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))

    def missing(self, currencies: set[str]) -> list[str]:
        """Which of these currencies have no rate in any month."""
        return sorted(c for c in currencies if c != USD and not self.rates.get(c))
