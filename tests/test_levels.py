import pytest
from jsonschema import validate

from app.models import GrimoireSession, User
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
    schema_getter,
    start_session,
)

LEVEL_PATH = "/readers/{reader_id}/level"
schema_of = schema_getter(LEVEL_PATH, "patch")


# --- 1. DOWNGRADE & UPGRADE LEVEL BOUNDARIES -----------------------------------

@pytest.mark.parametrize(
    "current_level, new_level, active_loans, should_return_one, expected_status",
    [
        ("mage", "apprentice", LEVEL_LIMITS["apprentice"], False, 200),  # CC-38
        ("archmage", "mage", LEVEL_LIMITS["mage"], False, 200),  # CC-40
        ("mage", "apprentice", LEVEL_LIMITS["apprentice"] + 1, False, 409),  # CC-39
        ("archmage", "mage", LEVEL_LIMITS["mage"] + 1, False, 409),  # CC-41
        ("mage", "apprentice", LEVEL_LIMITS["apprentice"] + 1, True, 200),  # LVL-05: returned don't count
        ("apprentice", "mage", LEVEL_LIMITS["apprentice"], False, 200),  # LVL-04: upgrade always allowed
        ("mage", "mage", 1, False, 200),  # No-op level change
    ],
)
def test_change_level_limits_and_boundaries(
    client, db, current_level, new_level, active_loans, should_return_one, expected_status
):
    librarian = make_librarian(db)
    reader = make_reader(db, current_level, WITHIN_HALL_HOURS)

    created_loans = []
    for _ in range(active_loans):
        borrowed = borrow(client, reader, make_book(db).id)
        assert borrowed.status_code == 201  # setup: the boundary is only tested if every loan exists
        created_loans.append(borrowed.json())
    if should_return_one:
        assert return_loan(client, reader, created_loans[0]["loan_id"]).status_code == 200

    response = change_level(client, librarian, reader.id, new_level)

    assert response.status_code == expected_status
    db.refresh(reader)

    if expected_status == 200:
        validate(response.json(), schema_of(200))
        assert response.json() == {"reader_id": reader.id, "level": new_level}
        assert reader.level == new_level
    else:
        body = assert_error_response(response, 409, LEVEL_PATH, "patch")
        limit = LEVEL_LIMITS[new_level]
        assert body["detail"] == (
            f"Cannot downgrade to {new_level}: the limit is {limit} books on loan, "
            f"but this reader has {limit + 1}"
        )
        assert reader.level == current_level


# --- 2. AUTHENTICATION & ACCESS CONTROL ---------------------------------------

@pytest.mark.parametrize(
    "acting_user_factory, target_id_factory, expected_status, expected_fragment",
    [
        (lambda db: make_reader(db, "mage"), lambda db, r: make_reader(db, "apprentice").id, 403, "librarian"),
        (lambda db: make_reader(db, "apprentice"), lambda db, r: r.id, 403, "librarian"),
        (lambda db: make_reader(db, "mage"), lambda db, r: NONEXISTENT_USER_ID, 403, "librarian"),  # Role check before lookup
        (lambda db: make_librarian(db), lambda db, r: NONEXISTENT_USER_ID, 404, "Reader"),
        (lambda db: make_librarian(db), lambda db, r: make_librarian(db).id, 404, "Reader"),
    ],
)
def test_change_level_authorization_and_targets(
    client, db, acting_user_factory, target_id_factory, expected_status, expected_fragment
):  # LVL-03, AUTH-05, CC-43
    acting_user = acting_user_factory(db)
    target_id = target_id_factory(db, acting_user)
    levels_before = {user.id: user.level for user in db.query(User).all()}

    response = change_level(client, acting_user, target_id, "mage")

    assert_error_response(response, expected_status, LEVEL_PATH, "patch", expected_fragment=expected_fragment)
    db.expire_all()
    assert {user.id: user.level for user in db.query(User).all()} == levels_before  # a refusal changes nobody's level


# --- 3. EXISTING LOAN DUE DATE PRESERVATION (LVL-07) -------------------------

@pytest.mark.parametrize("target_level", ["archmage", "apprentice"])
def test_level_change_preserves_existing_loan_due_dates(client, db, target_level):
    librarian = make_librarian(db)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()

    assert change_level(client, librarian, reader.id, target_level).status_code == 200

    returned = return_loan(client, reader, loan["loan_id"]).json()
    assert returned["due_at"] == loan["due_at"]


# --- 4. MID-SESSION DOWNGRADE BEHAVIOR (GRM-08) ------------------------------

def test_downgrade_mid_session_lifecycle(client, db):
    librarian = make_librarian(db)
    mage = make_reader(db, "mage", WITHIN_HALL_HOURS)
    g1, g2 = make_grimoire(db), make_grimoire(db)

    session = start_session(client, mage, g1.id).json()

    # Downgrade doesn't cut short an active session
    assert change_level(client, librarian, mage.id, "apprentice").status_code == 200
    stored = db.query(GrimoireSession).filter_by(id=session["session_id"]).one()
    assert stored.ends_at.isoformat() == session["ends_at"]

    # But prevents starting new sessions due to level restriction
    response = start_session(client, mage, g2.id)
    assert response.status_code == 403
    assert "Mage" in response.json()["detail"]