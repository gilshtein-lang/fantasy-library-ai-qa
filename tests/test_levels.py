from datetime import datetime, time

import pytest
from jsonschema import validate

from app.rules.loan import LEVEL_LIMITS

from .conftest import (
    NONEXISTENT_USER_ID,
    TEST_DAY,
    assert_error_response,
    borrow,
    change_level,
    make_book,
    make_librarian,
    make_reader,
    return_loan,
    schema_for,
)

LEVEL_PATH = "/readers/{reader_id}/level"

# Borrowing (used here only as setup) requires hall hours; the level-change
# endpoint itself has no hall-hours restriction (only LOAN-11 and GRM-03 do).
WITHIN_HALL_HOURS = datetime.combine(TEST_DAY, time(11, 0, 0))


def schema_of(status_code: int) -> dict:
    return schema_for(LEVEL_PATH, "patch", status_code)


# --- LVL-05, LVL-06: the downgrade boundary (CC-38 to CC-41) ------------------


@pytest.mark.parametrize(
    ("current_level", "new_level"),
    [
        ("mage", "apprentice"),  # CC-38
        ("archmage", "mage"),  # CC-40
    ],
)
def test_downgrade_allowed_when_books_equal_the_new_limit(client, db, current_level, new_level):
    librarian = make_librarian(db)
    reader = make_reader(db, current_level, WITHIN_HALL_HOURS)
    limit = LEVEL_LIMITS[new_level]
    for _ in range(limit):
        assert borrow(client, reader, make_book(db).id).status_code == 201

    response = change_level(client, librarian, reader.id, new_level)

    assert response.status_code == 200
    validate(response.json(), schema_of(200))
    assert response.json() == {"reader_id": reader.id, "level": new_level}
    db.refresh(reader)
    assert reader.level == new_level


@pytest.mark.parametrize(
    ("current_level", "new_level"),
    [
        ("mage", "apprentice"),  # CC-39
        ("archmage", "mage"),  # CC-41
    ],
)
def test_downgrade_rejected_when_books_exceed_the_new_limit(client, db, current_level, new_level):
    librarian = make_librarian(db)
    reader = make_reader(db, current_level, WITHIN_HALL_HOURS)
    limit = LEVEL_LIMITS[new_level]
    for _ in range(limit + 1):
        assert borrow(client, reader, make_book(db).id).status_code == 201

    response = change_level(client, librarian, reader.id, new_level)

    body = assert_error_response(response, 409, LEVEL_PATH, "patch")
    assert str(limit) in body["detail"]
    assert str(limit + 1) in body["detail"]
    db.refresh(reader)
    assert reader.level == current_level  # rejected downgrade leaves the level unchanged


# --- LVL-04: upgrading is always allowed --------------------------------------


def test_upgrade_is_allowed_even_at_the_old_levels_limit(client, db):
    """An Apprentice at their own limit (2 books) is still freely upgraded: the
    limit that matters for a downgrade never applies to an upgrade."""
    librarian = make_librarian(db)
    reader = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    for _ in range(LEVEL_LIMITS["apprentice"]):
        assert borrow(client, reader, make_book(db).id).status_code == 201

    response = change_level(client, librarian, reader.id, "mage")

    assert response.status_code == 200
    db.refresh(reader)
    assert reader.level == "mage"


# --- LVL-03, AUTH-05: only a librarian may change a level (CC-43) ------------


def test_reader_cannot_change_another_readers_level(client, db):
    reader = make_reader(db, "mage")
    other_reader = make_reader(db, "apprentice")

    response = change_level(client, reader, other_reader.id, "mage")

    assert_error_response(response, 403, LEVEL_PATH, "patch")
    db.refresh(other_reader)
    assert other_reader.level == "apprentice"


def test_reader_cannot_change_their_own_level(client, db):
    reader = make_reader(db, "apprentice")

    response = change_level(client, reader, reader.id, "archmage")

    assert_error_response(response, 403, LEVEL_PATH, "patch")
    db.refresh(reader)
    assert reader.level == "apprentice"


# --- LVL-07: a level change does not alter due dates of existing loans -------


def test_level_change_does_not_alter_due_dates_of_existing_loans(client, db):
    librarian = make_librarian(db)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()

    response = change_level(client, librarian, reader.id, "archmage")
    assert response.status_code == 200

    returned = return_loan(client, reader, loan["loan_id"]).json()
    assert returned["due_at"] == loan["due_at"]


# --- Only a reader has a level to change --------------------------------------


def test_change_level_for_a_nonexistent_reader_is_rejected(client, db):
    librarian = make_librarian(db)

    response = change_level(client, librarian, NONEXISTENT_USER_ID, "mage")

    assert_error_response(response, 404, LEVEL_PATH, "patch")


def test_change_level_for_a_librarian_id_is_rejected(client, db):
    """A librarian has no level (LVL-02 is a reader-only guarantee): using a
    librarian's own id as the target looks exactly like an unknown reader."""
    librarian = make_librarian(db)
    other_librarian = make_librarian(db)

    response = change_level(client, librarian, other_librarian.id, "mage")

    assert_error_response(response, 404, LEVEL_PATH, "patch")
