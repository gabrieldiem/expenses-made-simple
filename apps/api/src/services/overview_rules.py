"""The overview's arithmetic, as pure functions of converted purchases. No database, no clock."""

import calendar
from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import date, timedelta

from services.catalog import is_own, load_categories, unsorted_category
from services.money import format_month, month_start
from services.overview_types import (
    CategoryShare,
    DaySpend,
    Insight,
    Largest,
    MerchantShare,
    MonthTiles,
    Slice,
    Spend,
    WeekdaySpend,
)


def days_in(month: date) -> int:
    """How many days the month has."""
    return calendar.monthrange(month.year, month.month)[1]


def days_counted(month: date, today: date) -> int:
    """Days of the month that have happened: all of them, or up to today in the current one."""
    if month_start(today) == month:
        return today.day
    return days_in(month)


def in_month(spends: Iterable[Spend], month: date, through_day: int | None = None) -> list[Spend]:
    """The purchases of one month, optionally only up to a day of it."""
    last = through_day or 31
    return [s for s in spends if month_start(s.occurred_on) == month and s.occurred_on.day <= last]


def total(spends: Iterable[Spend]) -> int:
    """Sum of the converted values."""
    return sum(s.value for s in spends)


def cumulative(spends: list[Spend], days: int) -> list[int]:
    """Running total at the end of each day 1..days."""
    by_day: dict[int, int] = defaultdict(int)
    for spend in spends:
        by_day[spend.occurred_on.day] += spend.value
    running, out = 0, []
    for day in range(1, days + 1):
        running += by_day[day]
        out.append(running)
    return out


def group(spends: Iterable[Spend], key: Callable[[Spend], str]) -> dict[str, tuple[int, int]]:
    """value and count per key."""
    out: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for spend in spends:
        entry = out[key(spend)]
        entry[0] += spend.value
        entry[1] += 1
    return {k: (v[0], v[1]) for k, v in out.items()}


def slices(grouped: dict[str, tuple[int, int]], order: list[str] | None = None) -> list[Slice]:
    """Slices in the given order (keeping empty ones), or largest first."""
    keys = order if order is not None else sorted(grouped, key=lambda k: -grouped[k][0])
    return [
        Slice(key=k, value=grouped.get(k, (0, 0))[0], count=grouped.get(k, (0, 0))[1]) for k in keys
    ]


def category_shares(month: list[Spend], previous: list[Spend]) -> list[CategoryShare]:
    """Every category with spending in either period, largest first; Unsorted last. A person's
    own categories count like the built-in ones."""
    now, before = group(month, lambda s: s.category), group(previous, lambda s: s.category)
    built_in = [c.id for c in load_categories()]
    own = sorted(c for c in {*now, *before} if is_own(c))
    ids = built_in + own + [unsorted_category().id]
    shares = [
        CategoryShare(c, now.get(c, (0, 0))[0], before.get(c, (0, 0))[0], now.get(c, (0, 0))[1])
        for c in ids
        if c in now or c in before
    ]
    return sorted(shares, key=lambda s: (s.category == unsorted_category().id, -s.value))


def month_tiles(month: date, spends: list[Spend], today: date) -> MonthTiles:
    """The tiles' numbers for one month."""
    counted = days_counted(month, today)
    return MonthTiles(
        month=month,
        daily_average=total(spends) // max(counted, 1),
        purchases=len(spends),
        largest=max((s.value for s in spends), default=0),
        recurring=total(s for s in spends if s.recurring),
    )


def largest(spends: list[Spend]) -> Largest | None:
    """The biggest purchase, earliest on a tie."""
    if not spends:
        return None
    best = max(spends, key=lambda s: (s.value, -s.occurred_on.toordinal()))
    return Largest(best.merchant_name, best.value, best.occurred_on)


def calendar_days(spends: list[Spend], start: date, end: date) -> list[DaySpend]:
    """One entry per day from start to end, including days with nothing."""
    by_day = group(spends, lambda s: s.occurred_on.isoformat())
    out, day = [], start
    while day <= end:
        value, count = by_day.get(day.isoformat(), (0, 0))
        out.append(DaySpend(day, value, count))
        day += timedelta(days=1)
    return out


def top_merchants(
    spends: list[Spend], limit: int, looks: dict | None = None
) -> tuple[list[MerchantShare], int]:
    """The `limit` biggest merchants, and what everyone else adds up to."""
    totals: dict = defaultdict(lambda: [0, 0, None])
    for spend in spends:
        entry = totals[spend.merchant_id]
        entry[0] += spend.value
        entry[1] += 1
        entry[2] = spend
    ranked = sorted(totals.items(), key=lambda item: (-item[1][0], item[1][2].merchant_name))
    looks = looks or {}
    top = [
        MerchantShare(
            mid, e[2].merchant_name, e[2].category, e[0], e[1], *looks.get(mid, (None, None))
        )
        for mid, e in ranked[:limit]
    ]
    return top, total(spends) - sum(m.value for m in top)


def weekdays(spends: list[Spend], month: date, today: date) -> list[WeekdaySpend]:
    """Average per occurrence of each weekday in the counted days of the month."""
    counted = days_counted(month, today)
    occurrences = [0] * 7
    for day in range(1, counted + 1):
        occurrences[month.replace(day=day).weekday()] += 1
    sums = [0] * 7
    for spend in spends:
        sums[spend.occurred_on.weekday()] += spend.value
    return [
        WeekdaySpend(wd, sums[wd] // occurrences[wd] if occurrences[wd] else 0, occurrences[wd])
        for wd in range(7)
    ]


def mover_insight(shares: list[CategoryShare], previous_month: date | None) -> Insight:
    """The category that changed most against the same point of last month."""
    if previous_month is None:
        return Insight("insight_first_month")
    candidates = [s for s in shares if s.category != unsorted_category().id]
    if not candidates:
        return Insight("insight_first_month")
    best = max(candidates, key=lambda s: abs(s.value - s.previous_value))
    change = best.value - best.previous_value
    return Insight(
        "insight_moved",
        {
            "category": best.category,
            "value": abs(change),
            "direction": "more" if change >= 0 else "less",
            "month": format_month(previous_month),
        },
    )


def unsorted_insight(spends: list[Spend]) -> Insight:
    """How much is still waiting for the person to say what it was."""
    waiting = [s for s in spends if s.trust == "review"]
    if not waiting:
        return Insight("insight_all_sorted")
    merchants = len({s.merchant_id for s in waiting})
    return Insight(
        "insight_unsorted", {"value": total(waiting), "count": len(waiting), "merchants": merchants}
    )


def pace_insight(spends: list[Spend], counted: int, month_days: int, due_recurring: int) -> Insight:
    """Where the month is heading: everyday pace for the days left, plus bills still due."""
    everyday = total(s for s in spends if not s.recurring)
    projected = total(spends) + due_recurring + everyday * (month_days - counted) // max(counted, 1)
    return Insight("insight_pace", {"value": projected})


def busiest_day_insight(spends: list[Spend]) -> Insight | None:
    """The day of the month that cost the most."""
    by_day = group(spends, lambda s: s.occurred_on.isoformat())
    if not by_day:
        return None
    day, (value, count) = max(by_day.items(), key=lambda item: (item[1][0], item[0]))
    return Insight("insight_busiest_day", {"day": day, "value": value, "count": count})
