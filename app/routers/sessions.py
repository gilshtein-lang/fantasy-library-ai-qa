from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session as DbSession

from ..clock import now_for
from ..db import get_db
from ..deps import get_current_user
from ..locks import lock_item, lock_reader
from ..models import GrimoireSession, Item, User
from ..queries import reader_active_session, reader_has_overdue_loan
from ..rules.grimoire import (
    busy_rejection,
    hours_rejection,
    level_rejection,
    reader_busy_rejection,
    session_end,
)
from ..rules.loan import block_rejection

router = APIRouter()


class StartSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_id: int = Field(ge=1)


class SessionResponse(BaseModel):
    session_id: int
    item_id: int
    started_at: datetime
    ends_at: datetime


@router.post("/me/sessions", status_code=201, response_model=SessionResponse)
def start_session(
    body: StartSessionRequest,
    current_user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
):
    # AUTH-06 by construction: the acting reader always comes from the token, never from the request.
    if current_user.role != "reader":
        raise HTTPException(status_code=403, detail="Only readers can start grimoire sessions")  # AUTH-05
    reader = current_user

    item = db.get(Item, body.item_id)
    if item is None or item.kind != "grimoire":
        raise HTTPException(status_code=404, detail="Grimoire not found")

    started_at = now_for(reader)

    reason = level_rejection(reader.level)
    if reason is not None:
        raise HTTPException(status_code=403, detail=reason)

    reason = block_rejection(reader_has_overdue_loan(db, reader.id, started_at))
    if reason is not None:
        raise HTTPException(status_code=403, detail=reason)  # GRM-07, OVD-05

    reason = hours_rejection(started_at)
    if reason is not None:
        raise HTTPException(status_code=409, detail=reason)

    # GRM-06: two requests of the same reader, even for different grimoires, must not both
    # pass the check below before either has inserted its session.
    lock_reader(db, reader.id)

    readers_active = reader_active_session(db, reader.id, started_at)
    reason = reader_busy_rejection(started_at, readers_active.ends_at if readers_active else None)
    if reason is not None:
        db.rollback()
        raise HTTPException(status_code=409, detail=reason)

    # GRM-10: lock this grimoire's row (a different grimoire is untouched, so GRM-04's
    # per-grimoire limit still allows those in parallel, CC-14), making the busy check
    # and the insert below atomic.
    if not lock_item(db, item.id):
        db.rollback()
        raise HTTPException(status_code=404, detail="Grimoire not found")  # removed while this request waited (CAT-04)

    active = (
        db.query(GrimoireSession)
        .filter(GrimoireSession.item_id == item.id, GrimoireSession.ends_at > started_at)
        .order_by(GrimoireSession.ends_at.desc())
        .first()
    )
    reason = busy_rejection(started_at, active.ends_at if active else None)
    if reason is not None:
        db.rollback()  # release the lock promptly instead of holding it until close()
        raise HTTPException(status_code=409, detail=reason)

    session = GrimoireSession(
        reader_id=reader.id,
        item_id=item.id,
        started_at=started_at,
        ends_at=session_end(started_at),
    )
    db.add(session)
    db.commit()
    return SessionResponse(
        session_id=session.id,
        item_id=item.id,
        started_at=session.started_at,
        ends_at=session.ends_at,
    )
