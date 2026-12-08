"""The overview. Money is in minor units of `currency` unless the field says `original`."""

import uuid
from datetime import date
from pydantic import BaseModel, ConfigDict

from models.common import Month, RateText


class _Model(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SliceResponse(_Model):
    """A part of the month."""

    key: str
    value: int
    count: int
    label: str | None
    original: int | None


class CategoryShareResponse(_Model):
    """A category now and at the same point of last month."""

    category: str
    value: int
    previous_value: int
    count: int


class MonthCategoriesResponse(_Model):
    """A month of the history chart."""

    month: Month
    total: int
    in_progress: bool
    by_category: dict[str, int]


class MonthTilesResponse(_Model):
    """The tiles for one month."""

    month: Month
    daily_average: int
    purchases: int
    largest: int
    recurring: int


class LargestResponse(_Model):
    """The month's biggest purchase."""

    merchant_name: str
    value: int
    occurred_on: date


class DaySpendResponse(_Model):
    """A day of the heatmap."""

    day: date
    value: int
    count: int


class MerchantShareResponse(_Model):
    """One of the biggest merchants."""

    merchant_id: uuid.UUID
    name: str
    category: str
    value: int
    count: int
    emoji: str | None
    logo_version: int | None


class WeekdayResponse(_Model):
    """0 is Monday."""

    weekday: int
    average: int
    days: int


class RecurringResponse(_Model):
    """A subscription or bill."""

    merchant_id: uuid.UUID
    name: str
    category: str
    day_of_month: int
    amount_minor: int
    currency: str
    value: int | None
    next_on: date
    emoji: str | None
    logo_version: int | None


class InsightResponse(_Model):
    """An i18n key with its variables."""

    key: str
    vars: dict[str, str | int]


class OverviewResponse(_Model):
    # pylint: disable=too-many-instance-attributes
    """Everything the overview page shows."""

    month: Month
    currency: str
    today: date
    months: list[Month]
    in_progress: bool
    days_counted: int
    days_in_month: int
    total: int
    previous_month: Month | None
    previous_total: int | None
    rates: dict[str, RateText]
    missing_rates: list[str]
    cumulative: list[int]
    previous_cumulative: list[int]
    tiles: list[MonthTilesResponse]
    largest: LargestResponse | None
    charged_in: list[SliceResponse]
    categories: list[CategoryShareResponse]
    payment_methods: list[SliceResponse]
    fixed: list[SliceResponse]
    trust: list[SliceResponse]
    history: list[MonthCategoriesResponse]
    days: list[DaySpendResponse]
    top_merchants: list[MerchantShareResponse]
    others: int
    weekdays: list[WeekdayResponse]
    recurring: list[RecurringResponse]
    insights: list[InsightResponse]
