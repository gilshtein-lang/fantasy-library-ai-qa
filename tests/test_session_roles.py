import pytest
from jsonschema import validate

from .conftest import (
    NONEXISTENT_ITEM_ID,
    OUTSIDE_HALL_HOURS,
    WITHIN_HALL_HOURS,
    assert_error_response,
    make_book,
    make_grimoire,
    make_librarian,
    make_reader,
    schema_getter,
    start_session,
)

schema_of = schema_getter("/me/sessions", "post")


# --- 1. AUTH-05 & ROLE PRECEDENCE (LIBRARIAN REJECTION) -----------------------

@pytest.mark.parametrize(
    "clock_time, target_item_factory",
    [
        (WITHIN_HALL_HOURS, lambda db: make_grimoire(db).id),  # CC-45: Standard grimoire
        (WITHIN_HALL_HOURS, lambda db: NONEXISTENT_ITEM_ID),  # Role before item lookup (403, not 404)
        (OUTSIDE_HALL_HOURS, lambda db: make_grimoire(db).id),  # Role before hall hours (403, not 409)
    ],
)
def test_librarian_cannot_start_grimoire_session(client, db, clock_time, target_item_factory):
    librarian = make_librarian(db, clock_time=clock_time)
    item_id = target_item_factory(db)

    response = start_session(client, librarian, item_id)

    assert_error_response(response, 403, "/me/sessions", "post")


# --- 2. ITEM TYPE & EXISTENCE CHECK (READER 404 RESPONSES) -------------------

@pytest.mark.parametrize(
    "item_factory",
    [
        lambda db: NONEXISTENT_ITEM_ID,  # Nonexistent item
        lambda db: make_book(db).id,      # Ordinary book instead of a grimoire
    ],
)
def test_reader_gets_404_for_invalid_or_non_grimoire_item(client, db, item_factory):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    item_id = item_factory(db)

    response = start_session(client, reader, item_id)

    assert_error_response(response, 404, "/me/sessions", "post")


# --- 3. HAPPY PATH REGRESSION ------------------------------------------------

def test_reader_can_still_start_a_session_after_role_check(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire = make_grimoire(db)

    response = start_session(client, reader, grimoire.id)

    assert response.status_code == 201
    validate(response.json(), schema_of(201))