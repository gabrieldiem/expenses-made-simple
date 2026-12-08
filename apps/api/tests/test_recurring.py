"""Recurring charges: monthly, same day, similar amount. Everyday shops aren't subscriptions."""

import uuid
from datetime import date

from services.recurring import Charge, RecurringRule, find_recurring, next_charge_on

RULE = RecurringRule(min_months=2, day_tolerance=3, amount_tolerance_pct=25)
TODAY = date(2026, 12, 8)
NETFLIX, COTO, EDENOR, NEW = (uuid.uuid4() for _ in range(4))


def _monthly(merchant, day, amounts, currency="ARS"):
    months = [date(2026, 10, 1), date(2026, 11, 1), date(2026, 12, 1)][-len(amounts) :]
    return [Charge(merchant, m.replace(day=day), a, currency) for m, a in zip(months, amounts)]


def test_a_monthly_charge_on_the_same_day_is_recurring_with_its_next_date():
    found = find_recurring(_monthly(NETFLIX, 4, [15999, 15999, 15999]), TODAY, RULE)
    assert [(r.merchant_id, r.day_of_month, r.next_on) for r in found] == [
        (NETFLIX, 4, date(2027, 1, 4))
    ]


def test_bills_that_vary_within_the_tolerance_still_count():
    assert find_recurring(_monthly(EDENOR, 5, [42000, 50000]), TODAY, RULE)


def test_amounts_far_from_the_median_dont_count():
    assert not find_recurring(_monthly(EDENOR, 19, [42000, 90000, 43000]), TODAY, RULE)


def test_a_shop_visited_several_times_a_month_isnt_recurring():
    charges = _monthly(COTO, 5, [10000, 10000]) + _monthly(COTO, 7, [10000, 10000])
    assert not find_recurring(charges, TODAY, RULE)


def test_one_month_alone_isnt_enough():
    assert not find_recurring(_monthly(NEW, 2, [5000]), TODAY, RULE)


def test_the_next_charge_is_clamped_to_short_months():
    assert next_charge_on(31, date(2027, 1, 31)) == date(2027, 2, 28)
