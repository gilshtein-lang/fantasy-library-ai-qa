import os
from datetime import datetime
from zoneinfo import ZoneInfo

from .models import User

DEFAULT_TIME_ZONE = "Asia/Jerusalem"

TEST_MODE_VARIABLE = "TEST_MODE"
TEST_MODE_ON_VALUE = "1"


def is_test_mode() -> bool:
    """CLK-02: test mode is on only when the variable is exactly the "on" value.

    A missing variable, an empty one, "0", "false", "true", "yes", " 1": all mean off. The
    check is strict on purpose, so that a misspelt or half-meant value can never switch the
    stored reader clocks on in a real deployment (CLK-04). Read at every call, not at import.
    """
    return os.environ.get(TEST_MODE_VARIABLE) == TEST_MODE_ON_VALUE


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
    """The only source of Now (CLK-01), in whole seconds.

    In test mode (CLK-02) the reader's stored clock if there is one (CLK-03); otherwise, and
    always outside test mode, the real time (CLK-04). No request can set a stored clock.
    """
    moment = user.clock_time if is_test_mode() and user.clock_time is not None else real_now()
    return moment.replace(microsecond=0)
