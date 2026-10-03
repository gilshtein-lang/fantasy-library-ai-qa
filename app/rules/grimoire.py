from datetime import date, datetime, timedelta

from .loan import HALL_CLOSING, HALL_OPENING

SESSION_LENGTH = timedelta(hours=3)
LEVELS_WITH_ACCESS = {"mage", "archmage"}
OPENING = HALL_OPENING
LATEST_START = (datetime.combine(date.min, HALL_CLOSING) - SESSION_LENGTH).time()  # closing minus the session length


def session_end(start: datetime) -> datetime:
    return start + SESSION_LENGTH


def level_rejection(level: str | None) -> str | None:
    """GRM-01: the reason for a rejection, or None if the level may start a session."""
    if level in LEVELS_WITH_ACCESS:
        return None
    return "Your level is too low: only Mage and Archmage can start a grimoire session"


def hours_rejection(now: datetime) -> str | None:
    """GRM-03: the start window is 10:00:00 to 17:00:00 inclusive."""
    moment = now.time()
    if moment < OPENING:
        return f"The hall is closed: hall hours are {OPENING:%H:%M} to {HALL_CLOSING:%H:%M}"
    if moment > LATEST_START:
        return (
            f"Too late to start: a session lasts {SESSION_LENGTH // timedelta(hours=1)} hours "
            "and cannot be interrupted or shortened, "
            f"so it must end before the hall closes at {HALL_CLOSING:%H:%M}; the latest start is {LATEST_START:%H:%M}"
        )
    return None


def busy_rejection(now: datetime, active_session_end: datetime | None) -> str | None:
    """GRM-04, GRM-05: busy until active_session_end (exclusive); None if the grimoire is free."""
    if active_session_end is not None and now < active_session_end:
        return f"The grimoire is busy until {active_session_end.isoformat()}"
    return None


def reader_busy_rejection(now: datetime, active_session_end: datetime | None) -> str | None:
    """GRM-06: a reader can have at most one active session at a time."""
    if active_session_end is not None and now < active_session_end:
        return f"You already have an active grimoire session until {active_session_end.isoformat()}"
    return None
