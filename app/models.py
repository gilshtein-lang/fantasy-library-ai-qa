from datetime import date, datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(String, unique=True)
    password_hash: Mapped[str]
    role: Mapped[str]  # reader | librarian
    level: Mapped[str | None]  # apprentice | mage | archmage
    clock_time: Mapped[datetime | None]  # honoured only in test mode (CLK-02); empty: real time


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    kind: Mapped[str]  # book | grimoire
    copies: Mapped[int]


class GrimoireSession(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    reader_id: Mapped[int]
    item_id: Mapped[int]
    started_at: Mapped[datetime]
    ends_at: Mapped[datetime]


class Loan(Base):
    __tablename__ = "loans"

    id: Mapped[int] = mapped_column(primary_key=True)
    reader_id: Mapped[int]
    item_id: Mapped[int]
    borrowed_at: Mapped[datetime]
    due_at: Mapped[date]
    returned_at: Mapped[datetime | None]  # empty: still on loan


class Token(Base):
    __tablename__ = "tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    token: Mapped[str] = mapped_column(String, unique=True)
    user_id: Mapped[int]
    expires_at: Mapped[datetime]  # measured in real time (AUTH-08), not any reader's clock
