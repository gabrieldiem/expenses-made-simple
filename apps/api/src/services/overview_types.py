"""Data containers for the overview. Every money value is in minor units of the overview currency
unless it says `original`."""

import uuid
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Spend:
    # pylint: disable=too-many-instance-attributes
    """One purchase, converted to the overview currency. `trust`: you, ai or review."""

    id: uuid.UUID
    occurred_on: date
    value: int
    amount_minor: int
    currency: str
    merchant_id: uuid.UUID
    merchant_name: str
    category: str
    payment_method_id: uuid.UUID | None
    trust: str
    recurring: bool


@dataclass(frozen=True, slots=True)
class Slice:
    """A part of the month's whole. `label` is a name when the key isn't a code the web knows;
    `original` is the amount in the slice's own currency, for the currency split."""

    key: str
    value: int
    count: int = 0
    label: str | None = None
    original: int | None = None


@dataclass(frozen=True, slots=True)
class CategoryShare:
    """A category this month, and at the same point of the month before."""

    category: str
    value: int
    previous_value: int
    count: int


@dataclass(frozen=True, slots=True)
class MonthCategories:
    """One month of the history chart."""

    month: date
    total: int
    in_progress: bool
    by_category: dict[str, int]


@dataclass(frozen=True, slots=True)
class MonthTiles:
    """The stat tiles' numbers for one month, for their sparklines."""

    month: date
    daily_average: int
    purchases: int
    largest: int
    recurring: int


@dataclass(frozen=True, slots=True)
class Largest:
    """The biggest purchase of the month."""

    merchant_name: str
    value: int
    occurred_on: date


@dataclass(frozen=True, slots=True)
class DaySpend:
    """One square of the calendar heatmap."""

    day: date
    value: int
    count: int


@dataclass(frozen=True, slots=True)
class MerchantShare:
    """A merchant among the month's biggest."""

    merchant_id: uuid.UUID
    name: str
    category: str
    value: int
    count: int
    emoji: str | None = None
    logo_version: int | None = None


@dataclass(frozen=True, slots=True)
class WeekdaySpend:
    """Average spent on one day of the week. `weekday`: 0 is Monday."""

    weekday: int
    average: int
    days: int


@dataclass(frozen=True, slots=True)
class RecurringCharge:
    """A subscription or bill and its next charge."""

    merchant_id: uuid.UUID
    name: str
    category: str
    day_of_month: int
    amount_minor: int
    currency: str
    value: int | None
    next_on: date
    emoji: str | None = None
    logo_version: int | None = None


@dataclass(frozen=True, slots=True)
class Insight:
    """A sentence for the overview, as an i18n key plus variables."""

    key: str
    vars: dict[str, str | int] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Overview:
    # pylint: disable=too-many-instance-attributes
    """Everything the overview shows for one month, in one currency."""

    month: date
    currency: str
    today: date
    months: list[date]
    in_progress: bool
    days_counted: int
    days_in_month: int
    total: int
    previous_month: date | None
    previous_total: int | None
    rates: dict[str, Decimal]
    missing_rates: list[str]
    cumulative: list[int]
    previous_cumulative: list[int]
    tiles: list[MonthTiles]
    largest: Largest | None
    charged_in: list[Slice]
    categories: list[CategoryShare]
    payment_methods: list[Slice]
    fixed: list[Slice]
    trust: list[Slice]
    history: list[MonthCategories]
    days: list[DaySpend]
    top_merchants: list[MerchantShare]
    others: int
    weekdays: list[WeekdaySpend]
    recurring: list[RecurringCharge]
    insights: list[Insight]
