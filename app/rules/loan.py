from datetime import date, datetime, time, timedelta

HALL_OPENING = time(10, 0, 0)
HALL_CLOSING = time(20, 0, 0)  # exclusive: 20:00:00 itself is too late (LOAN-11)

LEVEL_LIMITS = {"apprentice": 2, "mage": 5, "archmage": 10}
LOAN_TERM_DAYS = {"apprentice": 7, "mage": 14, "archmage": 21}


def due_date(borrowed_at: datetime, level: str) -> date:
    """LOAN-04: the due date is the borrow date plus the loan term for the reader's level."""
    return borrowed_at.date() + timedelta(days=LOAN_TERM_DAYS[level])


def is_overdue(due: date, now: datetime) -> bool:
    """OVD-01, OVD-02, OVD-03: overdue starts at 00:00:00 on the day after the due date."""
    return now.date() > due


def hours_rejection(now: datetime) -> str | None:
    """LOAN-11: borrowing is only possible during hall hours, 10:00:00 up to (not including) 20:00:00."""
    moment = now.time()
    if moment < HALL_OPENING or moment >= HALL_CLOSING:
        return f"The hall is closed: hall hours are {HALL_OPENING:%H:%M} to {HALL_CLOSING:%H:%M}"
    return None


def block_rejection(has_overdue_loan: bool) -> str | None:
    """OVD-04, OVD-05: a reader with any overdue loan cannot borrow or start a grimoire session."""
    if has_overdue_loan:
        return "You have an overdue loan: return it before borrowing again or starting a grimoire session"
    return None


def duplicate_rejection(already_has_a_copy: bool) -> str | None:
    """LOAN-12: a reader cannot have two copies of the same book on loan at the same time."""
    if already_has_a_copy:
        return "You already have a copy of this book on loan"
    return None


def limit_rejection(level: str, active_loans: int) -> str | None:
    """LOAN-02: a borrow that would take the reader above the level limit is rejected."""
    limit = LEVEL_LIMITS[level]
    if active_loans >= limit:
        return f"You are at your limit of {limit} books on loan"
    return None


def availability_rejection(available_copies: int) -> str | None:
    """LOAN-13: rejected if no copy of the book is available."""
    if available_copies <= 0:
        return "All copies of this book are on loan"
    return None
