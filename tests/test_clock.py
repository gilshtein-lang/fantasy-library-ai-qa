from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.clock import now_for, real_now

from .conftest import FAR_EAST_ZONE, FAR_WEST_ZONE, TEST_DAY, make_reader, use_time_zone

# Two reads of the real clock in one test are a few milliseconds apart; a whole
# second of slack keeps these tests steady without hiding a whole-hour mistake.
SLACK = timedelta(seconds=2)


def test_real_time_is_read_in_the_configured_time_zone(monkeypatch):  # CLK-05
    use_time_zone(monkeypatch, FAR_EAST_ZONE)
    east = real_now()
    use_time_zone(monkeypatch, FAR_WEST_ZONE)
    west = real_now()

    assert abs((east - west) - timedelta(hours=26)) <= SLACK  # UTC+14 against UTC-12


def test_time_zone_defaults_to_the_lead_s_home_zone(monkeypatch):  # CLK-05
    monkeypatch.delenv("LIBRARY_TIME_ZONE", raising=False)
    expected = datetime.now(ZoneInfo("Asia/Jerusalem")).replace(tzinfo=None)

    assert abs(real_now() - expected) <= SLACK


def test_real_time_is_a_plain_moment_in_whole_seconds():  # CLK-07
    moment = real_now()

    assert moment.tzinfo is None  # stored and compared like every other hall-local time
    assert moment.microsecond == 0


def test_a_reader_whose_clock_was_never_set_uses_the_real_time(db, monkeypatch):  # CLK-03
    use_time_zone(monkeypatch, FAR_EAST_ZONE)
    fixed = datetime.combine(TEST_DAY, datetime.min.time()).replace(hour=11)
    unset_reader = make_reader(db, "mage")
    set_reader = make_reader(db, "mage", fixed)

    assert abs(now_for(unset_reader) - real_now()) <= SLACK
    assert now_for(set_reader) == fixed  # a set clock stays fixed and wins over the real time
