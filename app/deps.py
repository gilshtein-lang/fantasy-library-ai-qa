from datetime import datetime

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session as DbSession

from .db import get_db
from .models import Token, User


def get_bearer_token_value(authorization: str | None = Header(default=None)) -> str:
    """AUTH-04: a request without a token, or with a malformed header, is unauthenticated."""
    scheme, _, value = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not value:
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    return value


def get_current_token(
    token_value: str = Depends(get_bearer_token_value),
    db: DbSession = Depends(get_db),
) -> Token:
    """AUTH-04, AUTH-08: an unknown or expired token is unauthenticated. Real time, not any reader's clock."""
    token = db.query(Token).filter_by(token=token_value).one_or_none()
    if token is None or token.expires_at <= datetime.now():
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return token


def get_current_user(
    token: Token = Depends(get_current_token),
    db: DbSession = Depends(get_db),
) -> User:
    user = db.get(User, token.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user
