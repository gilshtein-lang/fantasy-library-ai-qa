from datetime import datetime

from .models import User


def now_for(user: User) -> datetime:
    """The only source of Now (CLK-01): the reader's own clock, else real time, whole seconds."""
    moment = user.clock_time if user.clock_time is not None else datetime.now()
    return moment.replace(microsecond=0)
