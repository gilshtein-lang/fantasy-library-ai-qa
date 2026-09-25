import itertools
from datetime import date, datetime, time
from pathlib import Path

import yaml
from jsonschema import validate

from app.models import Item, User
from app.rules.grimoire import OPENING
from app.security import hash_password

CONTRACT = yaml.safe_load((Path(__file__).parent.parent / "openapi.yaml").read_text())
RESPONSES = CONTRACT["paths"]["/me/sessions"]["post"]["responses"]

TEST_DAY = date(2026, 9, 24)
WITHIN_HALL_HOURS = datetime.combine(TEST_DAY, time(OPENING.hour + 2))
OUTSIDE_HALL_HOURS = datetime.combine(TEST_DAY, time(3, 0, 0))

_unique = itertools.count(1)


def schema_of(status_code: int) -> dict:
    return RESPONSES[str(status_code)]["content"]["application/json"]["schema"]


def make_user(db, role: str, level: str | None, clock_time: datetime) -> User:
    password = "test-password"
    user = User(
        login=f"user-{next(_unique)}",
        password_hash=hash_password(password),
        role=role,
        level=level,
        clock_time=clock_time,
    )
    db.add(user)
    db.commit()
    user.plain_password = password  # test-only convenience, not a mapped column
    return user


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


def start_session(client, user: User, item_id: int):
    token_response = client.post("/auth/login", json={"login": user.login, "password": user.plain_password})
    assert token_response.status_code == 200, token_response.json()
    token = token_response.json()["token"]

    return client.post(
        "/me/sessions",
        json={"item_id": item_id},
        headers={"Authorization": f"Bearer {token}"},
    )


def assert_forbidden(response) -> None:
    assert response.status_code == 403
    body = response.json()
    validate(body, schema_of(403))
    assert "detail" in body


def assert_not_found(response) -> None:
    assert response.status_code == 404
    body = response.json()
    validate(body, schema_of(404))
    assert "detail" in body


# --- AUTH-05: only a reader may start a grimoire session ---------------------


def test_librarian_cannot_start_grimoire_session(client, db):
    librarian = make_user(db, role="librarian", level=None, clock_time=WITHIN_HALL_HOURS)
    grimoire = make_grimoire(db)

    response = start_session(client, librarian, grimoire.id)

    assert_forbidden(response)


def test_librarian_rejected_even_for_a_nonexistent_item(client, db):
    """Role is checked before the item lookup: wrong role is 403, not 404."""
    librarian = make_user(db, role="librarian", level=None, clock_time=WITHIN_HALL_HOURS)

    response = start_session(client, librarian, item_id=999999)

    assert_forbidden(response)


def test_librarian_rejected_even_outside_hall_hours(client, db):
    """Role is checked before hall hours: wrong role is 403, not 409."""
    librarian = make_user(db, role="librarian", level=None, clock_time=OUTSIDE_HALL_HOURS)
    grimoire = make_grimoire(db)

    response = start_session(client, librarian, grimoire.id)

    assert_forbidden(response)


# --- Regression: a reader still gets 404 for a missing or non-grimoire item --


def test_reader_gets_404_for_a_nonexistent_item(client, db):
    reader = make_user(db, role="reader", level="mage", clock_time=WITHIN_HALL_HOURS)

    response = start_session(client, reader, item_id=999999)

    assert_not_found(response)


def test_reader_gets_404_for_an_ordinary_book(client, db):
    """A grimoire session can only be started for a grimoire, not an ordinary book."""
    reader = make_user(db, role="reader", level="mage", clock_time=WITHIN_HALL_HOURS)
    book = make_book(db)

    response = start_session(client, reader, book.id)

    assert_not_found(response)


def test_reader_can_still_start_a_session_after_the_role_check(client, db):
    """Regression: splitting off the role check must not break the existing happy path."""
    reader = make_user(db, role="reader", level="mage", clock_time=WITHIN_HALL_HOURS)
    grimoire = make_grimoire(db)

    response = start_session(client, reader, grimoire.id)

    assert response.status_code == 201
    validate(response.json(), schema_of(201))
