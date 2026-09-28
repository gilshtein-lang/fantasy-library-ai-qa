from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session as DbSession

from ..clock import now_for
from ..db import get_db
from ..deps import get_current_user
from ..models import Loan, User
from ..queries import reader_active_session, reader_has_overdue_loan
from ..rules.loan import is_overdue

router = APIRouter()


class LoanStatus(BaseModel):
    loan_id: int
    item_id: int
    due_at: date
    overdue: bool


class SessionStatus(BaseModel):
    session_id: int
    item_id: int
    ends_at: datetime


class ReaderStatus(BaseModel):
    blocked: bool
    open_loans: list[LoanStatus]
    active_session: SessionStatus | None


@router.get("/me/status", response_model=ReaderStatus)
def my_status(
    current_user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
):
    # CAT-06 is a reader-only view, same as /me/loans and /me/sessions (AUTH-05).
    if current_user.role != "reader":
        raise HTTPException(status_code=403, detail="Only readers have a status")
    reader = current_user

    now = now_for(reader)

    open_loans = (
        db.query(Loan)
        .filter(Loan.reader_id == reader.id, Loan.returned_at.is_(None))
        .order_by(Loan.due_at)
        .all()
    )
    active_session = reader_active_session(db, reader.id, now)

    return ReaderStatus(
        blocked=reader_has_overdue_loan(db, reader.id, now),  # OVD-04, OVD-05
        open_loans=[
            LoanStatus(
                loan_id=loan.id,
                item_id=loan.item_id,
                due_at=loan.due_at,
                overdue=is_overdue(loan.due_at, now),  # OVD-01, OVD-02
            )
            for loan in open_loans
        ],
        active_session=(
            SessionStatus(session_id=active_session.id, item_id=active_session.item_id, ends_at=active_session.ends_at)
            if active_session is not None
            else None
        ),
    )
