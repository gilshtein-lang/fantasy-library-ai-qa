from datetime import datetime, time, timedelta

SESSION_LENGTH = timedelta(hours=3)
LEVELS_WITH_ACCESS = {"mage", "archmage"}
OPENING = time(10, 0, 0)
LATEST_START = time(17, 0, 0)  # closing 20:00:00 minus the session length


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
        return "The hall is closed: hall hours are 10:00 to 20:00"
    if moment > LATEST_START:
        return (
            "Too late to start: a session lasts 3 hours and cannot be interrupted or shortened, "
            "so it must end before the hall closes at 20:00; the latest start is 17:00"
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
