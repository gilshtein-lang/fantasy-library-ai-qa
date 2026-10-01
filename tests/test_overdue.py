from datetime import datetime, time, timedelta

import pytest

from app.models import GrimoireSession, Loan
from app.rules.loan import LOAN_TERM_DAYS

from .conftest import (
    OUTSIDE_HALL_HOURS,
    TEST_DAY,
    WITHIN_HALL_HOURS,
    YEAR_BOUNDARY_BORROWED_ON,
    YEAR_BOUNDARY_DUE_ON,
    YEAR_BOUNDARY_LEVEL,
    age_loan_past_due,
    assert_error_response,
    borrow,
    make_book,
    make_grimoire,
    make_reader,
    my_status,
    return_loan,
    start_session,
    status_at,
)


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


def test_loan_not_overdue_on_its_due_date(client, db):  # CC-34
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


def test_reader_with_overdue_loan_cannot_borrow(client, db):  # CC-33
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=1)

    response = borrow(client, reader, make_book(db).id)

    assert_error_response(response, 403, "/me/loans", "post", expected_fragment="overdue")
    assert db.query(Loan).count() == 1  # nothing new was created


def test_block_checked_before_hall_hours_for_borrow(client, db):
    """Rule order: the overdue block is checked before hall hours."""
    reader = make_reader(db, "mage", OUTSIDE_HALL_HOURS)
    make_overdue_loan(db, reader, days_past_due=1)

    response = borrow(client, reader, make_book(db).id)

    assert response.status_code == 403  # not 409 (hours), even though hours would also reject
    assert "overdue" in response.json()["detail"]


# --- OVD-05, GRM-07: a reader with an overdue loan cannot start a session ----


def test_reader_with_overdue_loan_cannot_start_a_grimoire_session(client, db):  # CC-16
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=1)
    grimoire = make_grimoire(db)

    response = start_session(client, reader, grimoire.id)

    assert_error_response(response, 403, "/me/sessions", "post", expected_fragment="overdue")


def test_block_checked_before_hall_hours_for_sessions(client, db):
    """Rule order: the overdue block is checked before hall hours (mirrors GRM-01's ordering)."""
    reader = make_reader(db, "mage", OUTSIDE_HALL_HOURS)
    make_overdue_loan(db, reader, days_past_due=1)
    grimoire = make_grimoire(db)

    response = start_session(client, reader, grimoire.id)

    assert response.status_code == 403  # not 409 (hours)
    assert "overdue" in response.json()["detail"]


def test_block_checked_before_the_readers_own_busy_session(client, db):  # OVD-05 before GRM-06
    """Rule order: the overdue block is checked before the reader's own active session."""
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    assert start_session(client, reader, make_grimoire(db).id).status_code == 201  # now the reader is busy
    make_overdue_loan(db, reader, days_past_due=1)  # and blocked as well

    response = start_session(client, reader, make_grimoire(db).id)

    assert_error_response(response, 403, "/me/sessions", "post", expected_fragment="overdue")  # not 409 (busy)
    assert "active grimoire session" not in response.json()["detail"]
    assert db.query(GrimoireSession).count() == 1  # the rejection created nothing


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


def test_level_rejected_even_when_reader_is_also_blocked(client, db):
    """Rule order: level (GRM-01) is checked before the overdue block (GRM-07/OVD-05)."""
    apprentice = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    loan = borrow(client, apprentice, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=1)  # apprentice now blocked
    grimoire = make_grimoire(db)

    response = start_session(client, apprentice, grimoire.id)

    assert response.status_code == 403
    assert "Mage" in response.json()["detail"]  # the level message, not the overdue one


# --- OVD-06: an active session is never interrupted by becoming overdue -----


def test_becoming_overdue_does_not_touch_an_already_active_session(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire = make_grimoire(db)
    session = start_session(client, reader, grimoire.id).json()

    loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=1)  # reader becomes overdue/blocked

    stored = db.query(GrimoireSession).filter_by(id=session["session_id"]).one()
    assert stored.ends_at.isoformat() == session["ends_at"]  # unchanged: not cut short or cancelled
    status = my_status(client, reader).json()
    assert status["blocked"] is True  # the reader is overdue (OVD-04)...
    assert status["active_session"]["session_id"] == session["session_id"]  # ...but the session still shows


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


# --- OVD-01, OVD-02, OVD-03: the overdue boundary, second by second ----------
# Every test here borrows through the API and then moves only the reader's clock,
# so the whole chain (borrow -> due date -> status) is checked, not a back-dated row.


def last_second_of(day) -> datetime:
    return datetime.combine(day, time(23, 59, 59))


def first_second_of(day) -> datetime:
    return datetime.combine(day, time(0, 0, 0))


def assert_state(status: dict, *, overdue: bool) -> None:
    assert status["blocked"] is overdue
    assert [entry["overdue"] for entry in status["open_loans"]] == [overdue]


@pytest.mark.parametrize("level", ["apprentice", "mage", "archmage"])
def test_loan_becomes_overdue_at_the_first_second_after_the_due_date(client, db, level):  # CC-28, CC-29, CC-30
    reader = make_reader(db, level, WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()
    due = TEST_DAY + timedelta(days=LOAN_TERM_DAYS[level])
    assert loan["due_at"] == due.isoformat()

    assert_state(status_at(client, db, reader, last_second_of(due)), overdue=False)
    assert_state(status_at(client, db, reader, first_second_of(due + timedelta(days=1))), overdue=True)


def test_overdue_boundary_across_a_month_and_year_change(client, db):  # CC-31
    reader = make_reader(db, YEAR_BOUNDARY_LEVEL, datetime.combine(YEAR_BOUNDARY_BORROWED_ON, WITHIN_HALL_HOURS.time()))
    loan = borrow(client, reader, make_book(db).id).json()
    assert loan["due_at"] == YEAR_BOUNDARY_DUE_ON.isoformat()  # the same calendar fact as in test_loans.py

    assert_state(status_at(client, db, reader, last_second_of(YEAR_BOUNDARY_DUE_ON)), overdue=False)
    assert_state(status_at(client, db, reader, first_second_of(YEAR_BOUNDARY_DUE_ON + timedelta(days=1))), overdue=True)


def test_returning_on_the_last_second_of_the_due_date_never_blocks_the_reader(client, db):  # CC-37
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()
    last_second = last_second_of(TEST_DAY + timedelta(days=LOAN_TERM_DAYS["mage"]))
    assert_state(status_at(client, db, reader, last_second), overdue=False)

    response = return_loan(client, reader, loan["loan_id"])

    assert response.status_code == 200
    assert status_at(client, db, reader, last_second) == {"blocked": False, "open_loans": [], "active_session": None}


def test_returning_on_the_first_overdue_second_lifts_the_block_from_that_moment(client, db):  # CC-37
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()
    first_overdue = first_second_of(TEST_DAY + timedelta(days=LOAN_TERM_DAYS["mage"] + 1))
    assert_state(status_at(client, db, reader, first_overdue), overdue=True)  # blocked until it is returned

    response = return_loan(client, reader, loan["loan_id"])  # LOAN-08: returning is unrestricted

    assert response.status_code == 200
    assert status_at(client, db, reader, first_overdue) == {"blocked": False, "open_loans": [], "active_session": None}
