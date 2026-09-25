import itertools
import os
import tempfile
from datetime import date, datetime

# The database is chosen before the application is imported.
_db_file = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db_file}"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Item, User  # noqa: E402
from app.security import hash_password  # noqa: E402


@pytest.fixture
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db):
    return TestClient(app)


# --- Shared test data factories ----------------------------------------------
# Centralized here so every test file builds readers, librarians and items the
# same way, instead of each file keeping its own slightly different copy.

DEFAULT_PASSWORD = "test-password"

# One arbitrary calendar day: no rule under test depends on which day it is.
TEST_DAY = date(2026, 9, 24)

# An item id guaranteed not to exist, since every test starts from empty tables.
NONEXISTENT_ITEM_ID = 999999

_unique = itertools.count(1)


def make_reader(
    db,
    level: str = "mage",
    clock_time: datetime | None = None,
    login: str | None = None,
    password: str = DEFAULT_PASSWORD,
) -> User:
    reader = User(
        login=login or f"reader-{next(_unique)}",
        password_hash=hash_password(password),
        role="reader",
        level=level,
        clock_time=clock_time,
    )
    db.add(reader)
    db.commit()
    reader.plain_password = password  # test-only convenience, not a mapped column
    return reader


def make_librarian(
    db,
    clock_time: datetime | None = None,
    login: str | None = None,
    password: str = DEFAULT_PASSWORD,
) -> User:
    librarian = User(
        login=login or f"librarian-{next(_unique)}",
        password_hash=hash_password(password),
        role="librarian",
        level=None,
        clock_time=clock_time,
    )
    db.add(librarian)
    db.commit()
    librarian.plain_password = password
    return librarian


def make_grimoire(db) -> Item:
    grimoire = Item(title=f"Grimoire {next(_unique)}", kind="grimoire", copies=1)
    db.add(grimoire)
    db.commit()
    return grimoire


def make_book(db) -> Item:
    book = Item(title=f"Book {next(_unique)}", kind="book", copies=2)
    db.add(book)
    db.commit()
    return book


def login(client, user: User) -> str:
    """Log in as a user created by make_reader/make_librarian and return the token."""
    response = client.post("/auth/login", json={"login": user.login, "password": user.plain_password})
    assert response.status_code == 200, response.json()
    return response.json()["token"]


def start_session(client, user: User, item_id: int):
    token = login(client, user)
    return client.post(
        "/me/sessions",
        json={"item_id": item_id},
        headers={"Authorization": f"Bearer {token}"},
    )


def borrow(client, user: User, item_id: int):
    token = login(client, user)
    return client.post(
        "/me/loans",
        json={"item_id": item_id},
        headers={"Authorization": f"Bearer {token}"},
    )


def return_loan(client, user: User, loan_id: int):
    token = login(client, user)
    return client.post(
        f"/me/loans/{loan_id}/return",
        headers={"Authorization": f"Bearer {token}"},
    )


def resolve_schema_ref(contract: dict, schema: dict) -> dict:
    """Resolve a local '#/...' $ref against `contract`; jsonschema.validate can't do this itself."""
    if "$ref" in schema:
        target = contract
        for part in schema["$ref"].lstrip("#/").split("/"):
            target = target[part]
        return target
    return schema
