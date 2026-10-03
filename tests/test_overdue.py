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
    set_clock,
    start_session,
    status_at,
)


def make_overdue_loan(db, reader, *, days_past_due: int) -> Loan:
    """Insert an already-overdue loan directly for outside-hours setups."""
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


def last_second_of(day) -> datetime:
    return datetime.combine(day, time(23, 59, 59))


def first_second_of(day) -> datetime:
    return datetime.combine(day, time(0, 0, 0))


def assert_state(status: dict, *, overdue: bool) -> None:
    assert status["blocked"] is overdue
    assert [entry["overdue"] for entry in status["open_loans"]] == [overdue]


# --- 1. OVERDUE PRECEDENCE & ERROR ORDERING MATRIX ----------------------------

@pytest.mark.parametrize(
    "action_type, setup_case, expected_status, expected_path, expected_fragment, prohibited_fragment",
    [
        ("borrow", "outside_hours", 403, "/me/loans", "overdue", "closed"),
        ("session", "outside_hours", 403, "/me/sessions", "overdue", "closed"),
        ("session", "busy_session", 403, "/me/sessions", "overdue", "active grimoire session"),
        ("session", "apprentice_level", 403, "/me/sessions", "Mage", "overdue"),
    ],
)
def test_overdue_precedence_rules(
    client, db, action_type, setup_case, expected_status, expected_path, expected_fragment, prohibited_fragment
):  # OVD-05, GRM-01, GRM-06, GRM-07, DEC-51
    if setup_case == "outside_hours":
        reader = make_reader(db, "mage", OUTSIDE_HALL_HOURS)
        make_overdue_loan(db, reader, days_past_due=1)
    elif setup_case == "busy_session":
        reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
        assert start_session(client, reader, make_grimoire(db).id).status_code == 201
        make_overdue_loan(db, reader, days_past_due=1)
    elif setup_case == "apprentice_level":
        reader = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
        loan = borrow(client, reader, make_book(db).id).json()
        age_loan_past_due(db, loan["loan_id"], days_past_due=1)

    target_item_id = make_grimoire(db).id if action_type == "session" else make_book(db).id
    loans_before, sessions_before = db.query(Loan).count(), db.query(GrimoireSession).count()
    response = start_session(client, reader, target_item_id) if action_type == "session" else borrow(client, reader, target_item_id)

    assert_error_response(response, expected_status, expected_path, "post", expected_fragment=expected_fragment)
    if prohibited_fragment:
        assert prohibited_fragment not in response.json()["detail"]
    assert db.query(Loan).count() == loans_before  # the refusal created nothing
    assert db.query(GrimoireSession).count() == sessions_before


# --- 2. BORROW & SESSION ALLOWED / BLOCKED MATRIX -----------------------------

@pytest.mark.parametrize(
    "action_type, days_past_due, expected_status",
    [
        ("borrow", 0, 201),
        ("borrow", 1, 403),
        ("session", 0, 201),
        ("session", 1, 403),
    ],
)
def test_actions_blocked_by_due_date_boundary(
    client, db, action_type, days_past_due, expected_status
):  # OVD-01, OVD-02, OVD-04, OVD-05, CC-16, CC-18, CC-33, CC-34
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=days_past_due)

    if action_type == "borrow":
        response = borrow(client, reader, make_book(db).id)
        if expected_status == 403:
            assert_error_response(response, 403, "/me/loans", "post", expected_fragment="overdue")
            assert db.query(Loan).count() == 1
    else:
        response = start_session(client, reader, make_grimoire(db).id)
        if expected_status == 403:
            assert_error_response(response, 403, "/me/sessions", "post", expected_fragment="overdue")

    assert response.status_code == expected_status


# --- 3. OVERDUE LIFECYCLE & MULTI-LOAN RECOVERY -------------------------------

def test_overdue_block_lifecycle_and_multi_loan_return(client, db):  # OVD-07, LOAN-08, CC-17, CC-35, CC-36
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)

    # 1. Blocked reader can still return overdue loan (LOAN-08 + OVD-04)
    ovd1 = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, ovd1["loan_id"], days_past_due=1)
    assert borrow(client, reader, make_book(db).id).status_code == 403  # blocked until the loan is returned (OVD-07)
    assert return_loan(client, reader, ovd1["loan_id"]).status_code == 200
    assert borrow(client, reader, make_book(db).id).status_code == 201

    # 2. Return loan lifts session block (CC-17)
    ovd_session = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, ovd_session["loan_id"], days_past_due=1)
    grimoire = make_grimoire(db)
    assert start_session(client, reader, grimoire.id).status_code == 403
    return_loan(client, reader, ovd_session["loan_id"])
    assert start_session(client, reader, grimoire.id).status_code == 201  # the refused attempt left it free

    # 3. Partial return leaves block active; full return lifts it (CC-35 -> CC-36)
    l1 = borrow(client, reader, make_book(db).id).json()
    l2 = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, l1["loan_id"], days_past_due=1)
    age_loan_past_due(db, l2["loan_id"], days_past_due=1)

    return_loan(client, reader, l1["loan_id"])
    assert borrow(client, reader, make_book(db).id).status_code == 403  # CC-35

    return_loan(client, reader, l2["loan_id"])
    assert borrow(client, reader, make_book(db).id).status_code == 201  # CC-36


# --- 4. ACTIVE SESSION NON-INTERRUPTION (OVD-06) -----------------------------

def test_becoming_overdue_does_not_touch_an_already_active_session(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    session = start_session(client, reader, make_grimoire(db).id).json()

    loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=1)

    stored = db.query(GrimoireSession).filter_by(id=session["session_id"]).one()
    assert stored.ends_at.isoformat() == session["ends_at"]
    status = my_status(client, reader).json()
    assert status["blocked"] is True
    assert status["active_session"]["session_id"] == session["session_id"]


# --- 4b. THE BLOCK FOLLOWS THE ACTING READER'S OWN CLOCK (CLK-06) -------------

def test_overdue_block_follows_the_acting_readers_own_clock_not_another_readers(client, db):  # CLK-06, OVD-05
    """Two readers with identical loans and different clocks: the one whose own clock is past the
    due date is blocked, the other, on the due date itself, is not. The readers are set up in the
    two possible orders in one test, so neither "the first reader's clock" nor "the last reader's
    clock" nor the real time can give both answers."""
    due = TEST_DAY + timedelta(days=LOAN_TERM_DAYS["mage"])
    hall_time = WITHIN_HALL_HOURS.time()
    late_reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    punctual_reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    for reader in (late_reader, punctual_reader):
        assert borrow(client, reader, make_book(db).id).json()["due_at"] == due.isoformat()
    set_clock(db, late_reader, datetime.combine(due + timedelta(days=1), hall_time))
    set_clock(db, punctual_reader, datetime.combine(due, hall_time))

    blocked = start_session(client, late_reader, make_grimoire(db).id)
    allowed = start_session(client, punctual_reader, make_grimoire(db).id)

    assert_error_response(blocked, 403, "/me/sessions", "post", expected_fragment="overdue")
    assert allowed.status_code == 201, allowed.json()
    assert db.query(GrimoireSession).count() == 1  # only the punctual reader's session exists


# --- 5. SECOND-BY-SECOND OVERDUE BOUNDARY MATRIX -----------------------------

@pytest.mark.parametrize(
    "level, borrowed_on, due_date",
    [
        ("apprentice", TEST_DAY, TEST_DAY + timedelta(days=LOAN_TERM_DAYS["apprentice"])),
        ("mage", TEST_DAY, TEST_DAY + timedelta(days=LOAN_TERM_DAYS["mage"])),
        ("archmage", TEST_DAY, TEST_DAY + timedelta(days=LOAN_TERM_DAYS["archmage"])),
        (YEAR_BOUNDARY_LEVEL, YEAR_BOUNDARY_BORROWED_ON, YEAR_BOUNDARY_DUE_ON),
    ],
)
def test_loan_overdue_boundary_precision(client, db, level, borrowed_on, due_date):  # OVD-01..03, CC-28 to CC-31
    clock_time = datetime.combine(borrowed_on, WITHIN_HALL_HOURS.time())
    reader = make_reader(db, level, clock_time)
    loan = borrow(client, reader, make_book(db).id).json()
    assert loan["due_at"] == due_date.isoformat()

    assert_state(status_at(client, db, reader, last_second_of(due_date)), overdue=False)
    assert_state(status_at(client, db, reader, first_second_of(due_date + timedelta(days=1))), overdue=True)


# --- 6. RETURN TIME-BOUNDARY & STATUS CLEARANCE ------------------------------

@pytest.mark.parametrize(
    "return_time, expected_prior_overdue",
    [
        (last_second_of(TEST_DAY + timedelta(days=LOAN_TERM_DAYS["mage"])), False),
        (first_second_of(TEST_DAY + timedelta(days=LOAN_TERM_DAYS["mage"] + 1)), True),
    ],
)
def test_returning_loan_at_exact_boundaries_clears_status(
    client, db, return_time, expected_prior_overdue
):  # CC-37, LOAN-08
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()

    assert_state(status_at(client, db, reader, return_time), overdue=expected_prior_overdue)

    response = return_loan(client, reader, loan["loan_id"])
    assert response.status_code == 200
    assert status_at(client, db, reader, return_time) == {"blocked": False, "open_loans": [], "active_session": None}