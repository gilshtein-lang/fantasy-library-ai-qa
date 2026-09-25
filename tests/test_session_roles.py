from datetime import datetime, time
from pathlib import Path

import yaml
from jsonschema import validate

from app.rules.grimoire import OPENING

from .conftest import (
    NONEXISTENT_ITEM_ID,
    TEST_DAY,
    make_book,
    make_grimoire,
    make_librarian,
    make_reader,
    start_session,
)

CONTRACT = yaml.safe_load((Path(__file__).parent.parent / "openapi.yaml").read_text())
RESPONSES = CONTRACT["paths"]["/me/sessions"]["post"]["responses"]

WITHIN_HALL_HOURS = datetime.combine(TEST_DAY, time(OPENING.hour + 2))
OUTSIDE_HALL_HOURS = datetime.combine(TEST_DAY, time(3, 0, 0))


def schema_of(status_code: int) -> dict:
    return RESPONSES[str(status_code)]["content"]["application/json"]["schema"]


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
    librarian = make_librarian(db, clock_time=WITHIN_HALL_HOURS)
    grimoire = make_grimoire(db)

    response = start_session(client, librarian, grimoire.id)

    assert_forbidden(response)


def test_librarian_rejected_even_for_a_nonexistent_item(client, db):
    """Role is checked before the item lookup: wrong role is 403, not 404."""
    librarian = make_librarian(db, clock_time=WITHIN_HALL_HOURS)

    response = start_session(client, librarian, NONEXISTENT_ITEM_ID)

    assert_forbidden(response)


def test_librarian_rejected_even_outside_hall_hours(client, db):
    """Role is checked before hall hours: wrong role is 403, not 409."""
    librarian = make_librarian(db, clock_time=OUTSIDE_HALL_HOURS)
    grimoire = make_grimoire(db)

    response = start_session(client, librarian, grimoire.id)

    assert_forbidden(response)


# --- Regression: a reader still gets 404 for a missing or non-grimoire item --


def test_reader_gets_404_for_a_nonexistent_item(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)

    response = start_session(client, reader, NONEXISTENT_ITEM_ID)

    assert_not_found(response)


def test_reader_gets_404_for_an_ordinary_book(client, db):
    """A grimoire session can only be started for a grimoire, not an ordinary book."""
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = make_book(db)

    response = start_session(client, reader, book.id)

    assert_not_found(response)


def test_reader_can_still_start_a_session_after_the_role_check(client, db):
    """Regression: splitting off the role check must not break the existing happy path."""
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire = make_grimoire(db)

    response = start_session(client, reader, grimoire.id)

    assert response.status_code == 201
    validate(response.json(), schema_of(201))
