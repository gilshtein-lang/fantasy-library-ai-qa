from datetime import datetime, time, timedelta
from pathlib import Path

import yaml
from jsonschema import validate

from app.models import GrimoireSession, Loan

from .conftest import (
    TEST_DAY,
    borrow,
    make_book,
    make_grimoire,
    make_reader,
    resolve_schema_ref,
    return_loan,
    start_session,
)

CONTRACT = yaml.safe_load((Path(__file__).parent.parent / "openapi.yaml").read_text())
LOANS_RESPONSES = CONTRACT["paths"]["/me/loans"]["post"]["responses"]
SESSIONS_RESPONSES = CONTRACT["paths"]["/me/sessions"]["post"]["responses"]

WITHIN_HALL_HOURS = datetime.combine(TEST_DAY, time(11, 0, 0))
OUTSIDE_HALL_HOURS = datetime.combine(TEST_DAY, time(3, 0, 0))


def loans_schema(status_code: int) -> dict:
    return resolve_schema_ref(CONTRACT, LOANS_RESPONSES[str(status_code)]["content"]["application/json"]["schema"])


def sessions_schema(status_code: int) -> dict:
    return resolve_schema_ref(
        CONTRACT, SESSIONS_RESPONSES[str(status_code)]["content"]["application/json"]["schema"]
    )


def age_loan_past_due(db, loan_id: int, *, days_past_due: int) -> None:
    """Backdate a loan so it is `days_past_due` days overdue, the same way AUTH-08
    ages a token: writing directly to the stored row rather than waiting for real time."""
    loan = db.query(Loan).filter_by(id=loan_id).one()
    loan.due_at = TEST_DAY - timedelta(days=days_past_due)
    db.commit()


def make_overdue_loan(db, reader, *, days_past_due: int) -> Loan:
    """Insert an already-overdue loan directly, for setups where the reader's clock
    is outside hall hours and can't go through POST /me/loans to create one first."""
    loan = Loan(
        reader_id=reader.id,
        item_id=make_book(db).id,
        borrowed_at=WITHIN_HALL_HOURS,
        due_at=TEST_DAY - timedelta(days=days_past_due),
        returned_at=None,
    )
    db.add(loan)
    db.commit()
    return loan


# --- OVD-01, OVD-02, OVD-03: the due-date boundary ----------------------------


def test_loan_not_overdue_on_its_due_date(client, db):  # CC-18 for borrowing
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=0)  # due today, not yet overdue

    response = borrow(client, reader, make_book(db).id)  # blocked only if overdue

    assert response.status_code == 201


def test_loan_overdue_the_day_after_its_due_date(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=1)  # due yesterday: overdue since 00:00:00 today

    response = borrow(client, reader, make_book(db).id)

    assert response.status_code == 403


# --- OVD-04: a reader with an overdue loan cannot borrow ---------------------


def test_reader_with_overdue_loan_cannot_borrow(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=1)

    response = borrow(client, reader, make_book(db).id)

    assert response.status_code == 403
    body = response.json()
    validate(body, loans_schema(403))
    assert "overdue" in body["detail"]
    assert db.query(Loan).count() == 1  # nothing new was created


def test_block_checked_before_hall_hours_for_borrow(client, db):
    """Rule order: the overdue block is checked before hall hours."""
    reader = make_reader(db, "mage", OUTSIDE_HALL_HOURS)
    make_overdue_loan(db, reader, days_past_due=1)

    response = borrow(client, reader, make_book(db).id)

    assert response.status_code == 403  # not 409 (hours), even though hours would also reject
    assert "overdue" in response.json()["detail"]


# --- OVD-05, GRM-07: a reader with an overdue loan cannot start a session ----


def test_reader_with_overdue_loan_cannot_start_a_grimoire_session(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=1)
    grimoire = make_grimoire(db)

    response = start_session(client, reader, grimoire.id)

    assert response.status_code == 403
    body = response.json()
    validate(body, sessions_schema(403))
    assert "overdue" in body["detail"]


def test_block_checked_before_hall_hours_for_sessions(client, db):
    """Rule order: the overdue block is checked before hall hours (mirrors GRM-01's ordering)."""
    reader = make_reader(db, "mage", OUTSIDE_HALL_HOURS)
    make_overdue_loan(db, reader, days_past_due=1)
    grimoire = make_grimoire(db)

    response = start_session(client, reader, grimoire.id)

    assert response.status_code == 403  # not 409 (hours)
    assert "overdue" in response.json()["detail"]


def test_session_allowed_when_the_only_loan_is_due_today(client, db):  # CC-18 for sessions
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=0)  # due today: not overdue yet
    grimoire = make_grimoire(db)

    response = start_session(client, reader, grimoire.id)

    assert response.status_code == 201


def test_session_allowed_after_returning_the_overdue_loan(client, db):  # CC-17
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=1)
    grimoire = make_grimoire(db)
    blocked = start_session(client, reader, grimoire.id)
    assert blocked.status_code == 403

    return_loan(client, reader, loan["loan_id"])
    response = start_session(client, reader, grimoire.id)

    assert response.status_code == 201


# --- OVD-06: an active session is never interrupted by becoming overdue -----


def test_becoming_overdue_does_not_touch_an_already_active_session(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire = make_grimoire(db)
    session_response = start_session(client, reader, grimoire.id)
    assert session_response.status_code == 201
    session_id = session_response.json()["session_id"]

    loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=1)  # reader becomes overdue/blocked

    stored = db.query(GrimoireSession).filter_by(id=session_id).one()
    assert stored is not None  # the existing session was never touched or cancelled


# --- OVD-07: the block is lifted only once every overdue loan is returned ---


def test_block_lifted_after_returning_the_only_overdue_loan(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    overdue = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, overdue["loan_id"], days_past_due=1)
    blocked = borrow(client, reader, make_book(db).id)
    assert blocked.status_code == 403

    return_loan(client, reader, overdue["loan_id"])
    response = borrow(client, reader, make_book(db).id)

    assert response.status_code == 201


def test_block_persists_after_returning_one_of_two_overdue_loans(client, db):  # CC-35
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    first_overdue = borrow(client, reader, make_book(db).id).json()
    second_overdue = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, first_overdue["loan_id"], days_past_due=1)
    age_loan_past_due(db, second_overdue["loan_id"], days_past_due=1)

    return_loan(client, reader, first_overdue["loan_id"])  # one overdue loan remains
    response = borrow(client, reader, make_book(db).id)

    assert response.status_code == 403


def test_block_lifted_after_returning_both_of_two_overdue_loans(client, db):  # CC-35 -> CC-36
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    first_overdue = borrow(client, reader, make_book(db).id).json()
    second_overdue = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, first_overdue["loan_id"], days_past_due=1)
    age_loan_past_due(db, second_overdue["loan_id"], days_past_due=1)
    return_loan(client, reader, first_overdue["loan_id"])
    still_blocked = borrow(client, reader, make_book(db).id)
    assert still_blocked.status_code == 403  # CC-35: one overdue loan remains

    return_loan(client, reader, second_overdue["loan_id"])
    response = borrow(client, reader, make_book(db).id)

    assert response.status_code == 201  # CC-36: both overdue loans are now returned


def test_returning_an_overdue_loan_is_itself_unrestricted(client, db):  # LOAN-08 + OVD-04 interplay
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    overdue = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, overdue["loan_id"], days_past_due=1)

    response = return_loan(client, reader, overdue["loan_id"])  # returning while blocked must still work

    assert response.status_code == 200
