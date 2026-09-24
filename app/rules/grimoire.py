from datetime import datetime, timedelta

SESSION_LENGTH = timedelta(hours=3)


def session_end(start: datetime) -> datetime:
    return start + SESSION_LENGTH
