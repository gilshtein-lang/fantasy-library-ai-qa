import os
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session as DbSession

from ..clock import real_now
from ..db import get_db
from ..deps import get_current_token
from ..models import Token, User
from ..security import DUMMY_HASH, verify_password

router = APIRouter()

DEFAULT_TOKEN_LIFETIME_MINUTES = 60


def token_lifetime_minutes() -> int:
    return int(os.environ.get("TOKEN_LIFETIME_MINUTES", DEFAULT_TOKEN_LIFETIME_MINUTES))


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    login: str
    password: str


class LoginResponse(BaseModel):
    token: str


@router.post("/auth/login", status_code=200, response_model=LoginResponse)
def login(body: LoginRequest, db: DbSession = Depends(get_db)):
    user = db.query(User).filter_by(login=body.login).one_or_none()
    # verify_password always runs, even for an unknown login (against DUMMY_HASH), so the
    # response time does not reveal whether the login exists (AUTH-03).
    password_ok = verify_password(body.password, user.password_hash if user is not None else DUMMY_HASH)
    if user is None or not password_ok:
        raise HTTPException(status_code=401, detail="Invalid login or password")  # AUTH-03

    issued = Token(
        token=secrets.token_urlsafe(32),
        user_id=user.id,
        expires_at=real_now() + timedelta(minutes=token_lifetime_minutes()),  # AUTH-08: real time
    )
    db.add(issued)
    db.commit()
    return LoginResponse(token=issued.token)  # AUTH-02


@router.post("/auth/logout", status_code=204)
def logout(token: Token = Depends(get_current_token), db: DbSession = Depends(get_db)):
    db.delete(token)  # AUTH-07: after this, the token is rejected as unauthenticated
    db.commit()
