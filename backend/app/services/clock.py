"""Time helpers. Services receive a clock function instead of calling datetime.now() directly,
so tests can pin "today" to a fixed date (Dependency Injection)."""

import datetime as dt
from collections.abc import Callable

# India has no daylight saving, so a fixed +05:30 offset is exact. (zoneinfo would need the
# extra `tzdata` package on Windows, which has no built-in timezone database.)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30), name="IST")

DateClock = Callable[[], dt.date]
DateTimeClock = Callable[[], dt.datetime]


def today_ist() -> dt.date:
    return dt.datetime.now(IST).date()


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)
