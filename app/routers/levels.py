from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session as DbSession

from ..db import get_db
from ..deps import get_current_user
from ..locks import lock_reader
from ..models import Loan, User
from ..rules.lvl import level_change_rejection

router = APIRouter()


class LevelChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    level: Literal["apprentice", "mage", "archmage"]  # LVL-01: exactly three levels


class LevelChangeResponse(BaseModel):
    reader_id: int
    level: str


@router.patch("/readers/{reader_id}/level", status_code=200, response_model=LevelChangeResponse)
def change_level(
    body: LevelChangeRequest,
    reader_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
):
    # Role checked before the reader lookup, same as elsewhere: a reader gets 403
    # even for a nonexistent or another reader's id (LVL-03, AUTH-05, CC-43).
    if current_user.role != "librarian":
        raise HTTPException(status_code=403, detail="Only librarians can change a reader's level")

    # Locked before anything is read: a borrow by this reader that is in flight finishes first
    # or waits, so the count below is the count at the moment the level changes (LVL-05, LVL-06).
    lock_reader(db, reader_id)

    reader = db.get(User, reader_id)
    if reader is None or reader.role != "reader":
        db.rollback()
        raise HTTPException(status_code=404, detail="Reader not found")

    books_on_loan = (
        db.query(Loan).filter(Loan.reader_id == reader.id, Loan.returned_at.is_(None)).count()
    )  # LVL: "books on loan" excludes grimoire sessions, per the glossary

    reason = level_change_rejection(reader.level, body.level, books_on_loan)
    if reason is not None:
        db.rollback()
        raise HTTPException(status_code=409, detail=reason)  # LVL-06

    reader.level = body.level  # LVL-07: existing loans (and their due dates) are untouched
    db.commit()
    return LevelChangeResponse(reader_id=reader.id, level=reader.level)
