"""The `month` query parameter: YYYY-MM, defaulting to this month."""

from datetime import date

from services.errors import InvalidMonth
from services.money import month_start, parse_month


def month_or_current(value: str | None, today: date) -> date:
    """The month asked for, or the current one."""
    if not value:
        return month_start(today)
    try:
        return parse_month(value)
    except ValueError as error:
        raise InvalidMonth(value) from error
