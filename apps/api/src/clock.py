"""The one place that reads the wall clock. Services get `now` injected."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo


@dataclass(slots=True)
class _Shift:
    by: timedelta = timedelta(0)


_SHIFT = _Shift()


def utc_now() -> datetime:
    """Timezone-aware current time in UTC."""
    return datetime.now(UTC) + _SHIFT.by


def start_clock_at(moment: datetime) -> None:
    """Tests only: utc_now() reads `moment` now and keeps ticking from there."""
    _SHIFT.by = moment - datetime.now(UTC)


def reset_clock() -> None:
    """Tests only: back to the wall clock."""
    _SHIFT.by = timedelta(0)


def local_today(time_zone: str) -> date:
    """Today's date where the person lives (settings calendar.time_zone)."""
    return utc_now().astimezone(ZoneInfo(time_zone)).date()
