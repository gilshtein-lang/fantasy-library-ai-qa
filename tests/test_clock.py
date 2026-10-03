from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.clock import now_for, real_now

from .conftest import FAR_EAST_ZONE, FAR_WEST_ZONE, make_reader, on_test_day, use_time_zone

SLACK = timedelta(seconds=2)


@pytest.mark.parametrize(
    ("zone", "expected_zone"),
    [
        (FAR_EAST_ZONE, FAR_EAST_ZONE),
        (FAR_WEST_ZONE, FAR_WEST_ZONE),
        (None, "Asia/Jerusalem"),  # default zone
    ],
    ids=["far-east", "far-west", "default"],
)
def test_real_time_is_a_plain_whole_second_moment_in_the_library_zone(monkeypatch, zone, expected_zone):  # CLK-05, CLK-07
    if zone is None:
        monkeypatch.delenv("LIBRARY_TIME_ZONE", raising=False)
    else:
        use_time_zone(monkeypatch, zone)

    moment = real_now()

    assert abs(moment - datetime.now(ZoneInfo(expected_zone)).replace(tzinfo=None)) <= SLACK
    assert moment.tzinfo is None
    assert moment.microsecond == 0


@pytest.mark.parametrize("clock_is_set", [False, True], ids=["unset", "set"])
def test_now_for_uses_real_time_unless_the_reader_clock_is_set(db, monkeypatch, clock_is_set):  # CLK-03
    use_time_zone(monkeypatch, FAR_EAST_ZONE)
    fixed = on_test_day(time(11, 0, 0))
    reader = make_reader(db, "mage", fixed if clock_is_set else None)

    if clock_is_set:
        assert now_for(reader) == fixed  # a set clock stays fixed and wins over real time
    else:
        assert abs(now_for(reader) - real_now()) <= SLACK
