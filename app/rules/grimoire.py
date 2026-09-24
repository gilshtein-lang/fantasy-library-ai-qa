from datetime import datetime, timedelta

SESSION_LENGTH = timedelta(hours=3)
LEVELS_WITH_ACCESS = {"mage", "archmage"}


def session_end(start: datetime) -> datetime:
    return start + SESSION_LENGTH


def level_rejection(level: str | None) -> str | None:
    """GRM-01: the reason for a rejection, or None if the level may start a session."""
    if level in LEVELS_WITH_ACCESS:
        return None
    return "Your level is too low: only Mage and Archmage can start a grimoire session"
