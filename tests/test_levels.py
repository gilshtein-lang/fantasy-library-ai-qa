import pytest
from jsonschema import validate

from app.models import GrimoireSession
from app.rules.loan import LEVEL_LIMITS

from .conftest import (
    NONEXISTENT_USER_ID,
    WITHIN_HALL_HOURS,
    assert_error_response,
    borrow,
    change_level,
    make_book,
    make_grimoire,
    make_librarian,
    make_reader,
    return_loan,
    schema_for,
    start_session,
)

LEVEL_PATH = "/readers/{reader_id}/level"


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
    expected_message = (
        f"Cannot downgrade to {new_level}: the limit is {limit} books on loan, "
        f"but this reader has {limit + 1}"
    )
    assert body["detail"] == expected_message
    db.refresh(reader)
    assert reader.level == current_level  # rejected downgrade leaves the level unchanged


def test_returned_loans_are_not_counted_against_the_new_limit(client, db):  # LVL-05
    librarian = make_librarian(db)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    limit = LEVEL_LIMITS["apprentice"]
    # One loan over the new limit, but returned before the downgrade: it must not count.
    over_limit_loan = borrow(client, reader, make_book(db).id).json()
    for _ in range(limit):
        assert borrow(client, reader, make_book(db).id).status_code == 201
    return_loan(client, reader, over_limit_loan["loan_id"])

    response = change_level(client, librarian, reader.id, "apprentice")

    assert response.status_code == 200
    db.refresh(reader)
    assert reader.level == "apprentice"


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

    assert_error_response(response, 403, LEVEL_PATH, "patch", expected_fragment="librarian")
    db.refresh(other_reader)
    assert other_reader.level == "apprentice"


def test_reader_cannot_change_their_own_level(client, db):
    reader = make_reader(db, "apprentice")

    response = change_level(client, reader, reader.id, "archmage")

    assert_error_response(response, 403, LEVEL_PATH, "patch", expected_fragment="librarian")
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


def test_level_downgrade_does_not_alter_due_dates_of_existing_loans(client, db):
    """LVL-07 in the other direction: a downgrade also leaves due dates alone,
    even though (unlike an upgrade) it runs the books-on-loan limit check first."""
    librarian = make_librarian(db)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()  # 1 loan, within apprentice's limit of 2

    response = change_level(client, librarian, reader.id, "apprentice")
    assert response.status_code == 200

    returned = return_loan(client, reader, loan["loan_id"]).json()
    assert returned["due_at"] == loan["due_at"]  # still the mage-term due date, not recomputed


# --- Only a reader has a level to change --------------------------------------


def test_change_level_for_a_nonexistent_reader_is_rejected(client, db):
    librarian = make_librarian(db)

    response = change_level(client, librarian, NONEXISTENT_USER_ID, "mage")

    assert_error_response(response, 404, LEVEL_PATH, "patch", expected_fragment="Reader")


def test_change_level_for_a_librarian_id_is_rejected(client, db):
    """A librarian has no level (LVL-02 is a reader-only guarantee): using a
    librarian's own id as the target looks exactly like an unknown reader."""
    librarian = make_librarian(db)
    other_librarian = make_librarian(db)

    response = change_level(client, librarian, other_librarian.id, "mage")

    assert_error_response(response, 404, LEVEL_PATH, "patch", expected_fragment="Reader")


def test_reader_rejected_even_for_a_nonexistent_reader_id(client, db):
    """Role is checked before the reader lookup, same as elsewhere (see
    test_librarian_rejected_even_for_a_nonexistent_item): wrong role is 403,
    not 404, even when the target id doesn't exist at all."""
    reader = make_reader(db, "mage")

    response = change_level(client, reader, NONEXISTENT_USER_ID, "mage")

    assert_error_response(response, 403, LEVEL_PATH, "patch", expected_fragment="librarian")


# --- Setting a reader's level to their current level ("no-op") ----------------


def test_setting_a_readers_level_to_its_current_level_is_allowed(client, db):
    """The spec doesn't address this case explicitly. It has only one sane
    outcome in practice (a reader's books_on_loan can never exceed their own
    current level's limit, so even reading this as a "downgrade" would still
    pass the limit check) — this test simply pins that outcome down."""
    librarian = make_librarian(db)
    reader = make_reader(db, "mage")

    response = change_level(client, librarian, reader.id, "mage")

    assert response.status_code == 200
    db.refresh(reader)
    assert reader.level == "mage"


# --- GRM-08: a downgrade mid-session doesn't end the session, but blocks the next one


def test_downgrade_during_an_active_session_does_not_end_it(client, db):
    librarian = make_librarian(db)
    mage = make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire = make_grimoire(db)
    session = start_session(client, mage, grimoire.id).json()

    response = change_level(client, librarian, mage.id, "apprentice")

    assert response.status_code == 200
    stored = db.query(GrimoireSession).filter_by(id=session["session_id"]).one()
    assert stored.ends_at.isoformat() == session["ends_at"]


def test_reader_cannot_start_a_new_session_after_being_downgraded_mid_session(client, db):
    librarian = make_librarian(db)
    mage = make_reader(db, "mage", WITHIN_HALL_HOURS)
    first_grimoire = make_grimoire(db)
    second_grimoire = make_grimoire(db)
    start_session(client, mage, first_grimoire.id)
    change_level(client, librarian, mage.id, "apprentice")

    response = start_session(client, mage, second_grimoire.id)  # a different, free grimoire

    assert response.status_code == 403
    assert "Mage" in response.json()["detail"]  # rejected on level, not on being busy
