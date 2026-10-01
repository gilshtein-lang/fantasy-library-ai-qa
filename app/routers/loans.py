from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session as DbSession

from ..clock import now_for
from ..db import get_db
from ..deps import get_current_user
from ..locks import lock_item, lock_reader
from ..models import Item, Loan, User
from ..queries import reader_has_overdue_loan
from ..rules.loan import (
    availability_rejection,
    block_rejection,
    due_date,
    duplicate_rejection,
    hours_rejection,
    limit_rejection,
)

router = APIRouter()


class BorrowRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_id: int = Field(ge=1)


class LoanResponse(BaseModel):
    loan_id: int
    item_id: int
    borrowed_at: datetime
    due_at: date
    returned_at: datetime | None = None


@router.post("/me/loans", status_code=201, response_model=LoanResponse, response_model_exclude_none=True)
def borrow_book(
    body: BorrowRequest,
    current_user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
):
    # AUTH-06 by construction: the acting reader always comes from the token, never from the request.
    if current_user.role != "reader":
        raise HTTPException(status_code=403, detail="Only readers can borrow books")  # AUTH-05
    reader = current_user

    item = db.get(Item, body.item_id)
    if item is None or item.kind != "book":
        raise HTTPException(status_code=404, detail="Book not found")  # LOAN-03: a grimoire is not a book

    now = now_for(reader)

    reason = block_rejection(reader_has_overdue_loan(db, reader.id, now))
    if reason is not None:
        raise HTTPException(status_code=403, detail=reason)  # OVD-04

    reason = hours_rejection(now)
    if reason is not None:
        raise HTTPException(status_code=409, detail=reason)  # LOAN-11

    # LOAN-02, LOAN-12: two requests of the same reader, even for different books, must not
    # both pass the duplicate and limit checks below before either has inserted its loan.
    lock_reader(db, reader.id)
    db.refresh(reader)  # a level change committed while this request waited must count (LVL-06)

    already_has_a_copy = (
        db.query(Loan)
        .filter(Loan.reader_id == reader.id, Loan.item_id == item.id, Loan.returned_at.is_(None))
        .count()
        > 0
    )
    reason = duplicate_rejection(already_has_a_copy)
    if reason is not None:
        db.rollback()
        raise HTTPException(status_code=409, detail=reason)  # LOAN-12

    active_loans_for_reader = (
        db.query(Loan).filter(Loan.reader_id == reader.id, Loan.returned_at.is_(None)).count()
    )
    reason = limit_rejection(reader.level, active_loans_for_reader)
    if reason is not None:
        db.rollback()
        raise HTTPException(status_code=409, detail=reason)  # LOAN-02

    # LOAN-13: lock this book's row (a different book is untouched, so unrelated borrows still
    # proceed in parallel), making the availability check and the insert below atomic.
    if not lock_item(db, item.id):
        db.rollback()
        raise HTTPException(status_code=404, detail="Book not found")  # removed while this request waited (CAT-04)

    active_loans_for_item = db.query(Loan).filter(Loan.item_id == item.id, Loan.returned_at.is_(None)).count()
    available_copies = item.copies - active_loans_for_item
    reason = availability_rejection(available_copies)
    if reason is not None:
        db.rollback()  # release the lock promptly instead of holding it until close()
        raise HTTPException(status_code=409, detail=reason)  # LOAN-13

    loan = Loan(
        reader_id=reader.id,
        item_id=item.id,
        borrowed_at=now,
        due_at=due_date(now, reader.level),  # LOAN-04
        returned_at=None,
    )
    db.add(loan)
    db.commit()
    return LoanResponse(
        loan_id=loan.id,
        item_id=loan.item_id,
        borrowed_at=loan.borrowed_at,
        due_at=loan.due_at,
    )


@router.post("/me/loans/{loan_id}/return", status_code=200, response_model=LoanResponse)
def return_book(
    loan_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
):
    if current_user.role != "reader":
        raise HTTPException(status_code=403, detail="Only readers can return books")  # AUTH-05
    reader = current_user

    # Two returns of the same loan at once: the second waits here, then finds it already
    # returned (LOAN-07) instead of returning it a second time.
    lock_reader(db, reader.id)

    # Scoped to this reader's own active loans: a loan that exists but belongs to someone
    # else, or is already returned, looks exactly like "not found" (LOAN-07, AUTH-06) --
    # this never reveals whether the id belongs to another reader.
    loan = (
        db.query(Loan)
        .filter(Loan.id == loan_id, Loan.reader_id == reader.id, Loan.returned_at.is_(None))
        .first()
    )
    if loan is None:
        db.rollback()
        raise HTTPException(status_code=404, detail="Loan not found")

    # LOAN-08: returning is allowed regardless of block state or hall hours.
    loan.returned_at = now_for(reader)
    db.commit()
    return LoanResponse(
        loan_id=loan.id,
        item_id=loan.item_id,
        borrowed_at=loan.borrowed_at,
        due_at=loan.due_at,
        returned_at=loan.returned_at,
    )
