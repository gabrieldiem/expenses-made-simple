"""Recurring charges: subscriptions and bills, told apart from everyday spending.

A merchant is recurring when, in the last three months up to the reference month, it charged
in at least `min_months` of them, never more than once a month, on days of the month within
`day_tolerance` of each other, and amounts within `amount_tolerance_pct` of their median.
"""

import calendar
import uuid
from dataclasses import dataclass
from datetime import date
from statistics import median

from services.money import month_start, shift_month

_LOOKBACK_MONTHS = 3


@dataclass(frozen=True, slots=True)
class Charge:
    """One purchase, as recurring detection sees it."""

    merchant_id: uuid.UUID
    occurred_on: date
    amount_minor: int
    currency: str


@dataclass(frozen=True, slots=True)
class RecurringRule:
    """The tuning from settings.json → recurring."""

    min_months: int
    day_tolerance: int
    amount_tolerance_pct: int


@dataclass(frozen=True, slots=True)
class Recurring:
    """A merchant that charges every month: on which day, the last amount, and when it's next."""

    merchant_id: uuid.UUID
    day_of_month: int
    last_amount_minor: int
    currency: str
    next_on: date
    months_seen: int


def _is_regular(charges: list[Charge], rule: RecurringRule) -> bool:
    months = [month_start(c.occurred_on) for c in charges]
    if len(set(months)) < rule.min_months or len(set(months)) != len(months):
        return False
    if len({c.currency for c in charges}) != 1:
        return False
    days = [c.occurred_on.day for c in charges]
    if max(days) - min(days) > rule.day_tolerance:
        return False
    middle = median(c.amount_minor for c in charges)
    allowed = middle * rule.amount_tolerance_pct / 100
    return all(abs(c.amount_minor - middle) <= allowed for c in charges)


def next_charge_on(day_of_month: int, today: date) -> date:
    """The next date this day of the month comes up after today (clamped to short months)."""
    for offset in (0, 1):
        month = shift_month(month_start(today), offset)
        last_day = calendar.monthrange(month.year, month.month)[1]
        candidate = month.replace(day=min(day_of_month, last_day))
        if candidate > today:
            return candidate
    return shift_month(month_start(today), 2)


def find_recurring(charges: list[Charge], today: date, rule: RecurringRule) -> list[Recurring]:
    """Every recurring merchant as of `today`, soonest next charge first."""
    since = shift_month(month_start(today), 1 - _LOOKBACK_MONTHS)
    by_merchant: dict[uuid.UUID, list[Charge]] = {}
    for charge in charges:
        if since <= charge.occurred_on <= today:
            by_merchant.setdefault(charge.merchant_id, []).append(charge)
    found = []
    for merchant_id, own in by_merchant.items():
        if not _is_regular(own, rule):
            continue
        own.sort(key=lambda c: c.occurred_on)
        last = own[-1]
        day = round(median(c.occurred_on.day for c in own))
        found.append(
            Recurring(
                merchant_id=merchant_id,
                day_of_month=day,
                last_amount_minor=last.amount_minor,
                currency=last.currency,
                next_on=next_charge_on(day, today),
                months_seen=len(own),
            )
        )
    return sorted(found, key=lambda r: (r.next_on, str(r.merchant_id)))
