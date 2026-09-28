import os
from datetime import datetime
from zoneinfo import ZoneInfo

from .models import User

DEFAULT_TIME_ZONE = "Asia/Jerusalem"


def library_time_zone() -> ZoneInfo:
    """CLK-05: the one fixed time zone in which all dates and hall hours are evaluated."""
    return ZoneInfo(os.environ.get("LIBRARY_TIME_ZONE", DEFAULT_TIME_ZONE))


def real_now() -> datetime:
    """The real time in the library's time zone, as a plain moment in whole seconds.

    The only place that reads the system clock (CLK-01, CLK-05, CLK-07). Times are stored
    and compared without a zone, so every stored moment is already hall-local time.
    """
    return datetime.now(library_time_zone()).replace(tzinfo=None, microsecond=0)


def now_for(user: User) -> datetime:
    """The only source of Now (CLK-01): the reader's own clock, else real time, whole seconds."""
    moment = user.clock_time if user.clock_time is not None else real_now()
    return moment.replace(microsecond=0)
