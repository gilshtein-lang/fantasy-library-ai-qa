from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session as DbSession

from ..clock import now_for
from ..db import get_db
from ..models import GrimoireSession, Item, User
from ..rules.grimoire import (
    busy_rejection,
    hours_rejection,
    level_rejection,
    reader_busy_rejection,
    session_end,
)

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
    x_reader_login: str = Header(...),
    db: DbSession = Depends(get_db),
):
    reader = db.query(User).filter_by(login=x_reader_login, role="reader").one_or_none()
    item = db.get(Item, body.item_id)
    if reader is None or item is None or item.kind != "grimoire":
        raise HTTPException(status_code=404, detail="Reader or grimoire not found")

    started_at = now_for(reader)

    reason = level_rejection(reader.level)
    if reason is not None:
        raise HTTPException(status_code=403, detail=reason)

    reason = hours_rejection(started_at)
    if reason is not None:
        raise HTTPException(status_code=409, detail=reason)

    readers_active = (
        db.query(GrimoireSession)
        .filter(GrimoireSession.reader_id == reader.id, GrimoireSession.ends_at > started_at)
        .order_by(GrimoireSession.ends_at.desc())
        .first()
    )
    reason = reader_busy_rejection(started_at, readers_active.ends_at if readers_active else None)
    if reason is not None:
        raise HTTPException(status_code=409, detail=reason)

    active = (
        db.query(GrimoireSession)
        .filter(GrimoireSession.item_id == item.id, GrimoireSession.ends_at > started_at)
        .order_by(GrimoireSession.ends_at.desc())
        .first()
    )
    reason = busy_rejection(started_at, active.ends_at if active else None)
    if reason is not None:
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
