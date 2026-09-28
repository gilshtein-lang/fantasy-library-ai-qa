from datetime import datetime

from sqlalchemy.orm import Session as DbSession

from .models import GrimoireSession, Loan
from .rules.loan import is_overdue


def reader_has_overdue_loan(db: DbSession, reader_id: int, now: datetime) -> bool:
    """OVD-04, OVD-05: true if the reader has at least one loan overdue at `now`."""
    active_loans = db.query(Loan).filter(Loan.reader_id == reader_id, Loan.returned_at.is_(None)).all()
    return any(is_overdue(loan.due_at, now) for loan in active_loans)


def reader_active_session(db: DbSession, reader_id: int, now: datetime) -> GrimoireSession | None:
    """GRM-06: the reader's currently active grimoire session at `now`, if any."""
    return (
        db.query(GrimoireSession)
        .filter(GrimoireSession.reader_id == reader_id, GrimoireSession.ends_at > now)
        .order_by(GrimoireSession.ends_at.desc())
        .first()
    )
