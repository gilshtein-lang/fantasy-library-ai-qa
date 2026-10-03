"""The one place where the numbers from the spec (section 4, parameters table) are
written out as literals.

Every other test derives its boundaries from `app/rules/...`, which keeps them
short and in step with the code. The price is that a wrong constant in the rules
moves the code and its tests together, and nothing goes red. These tests are the
independent anchor: they compare the rule constants with the spec table, and one
of them checks the session length through the API with literal times (CC-04).
If the spec changes, this is the file to edit.
"""

from datetime import time, timedelta

from app.rules import grimoire, loan

from .conftest import make_grimoire, make_reader, on_test_day, start_session

SPEC_LEVEL_LIMITS = {"apprentice": 2, "mage": 5, "archmage": 10}
SPEC_LOAN_TERM_DAYS = {"apprentice": 7, "mage": 14, "archmage": 21}
SPEC_HALL_OPENING = time(10, 0, 0)
SPEC_HALL_CLOSING = time(20, 0, 0)
SPEC_LATEST_SESSION_START = time(17, 0, 0)
SPEC_SESSION_LENGTH = timedelta(hours=3)


# --- 1. SPEC CONSTANTS & BOUNDARIES ANCHORS ------------------------------------

def test_book_limits_per_level_match_the_spec_table():  # LOAN-02, CC-20 to CC-22
    assert loan.LEVEL_LIMITS == SPEC_LEVEL_LIMITS


def test_loan_terms_per_level_match_the_spec_table():  # LOAN-04, OVD-02, CC-28 to CC-31
    assert loan.LOAN_TERM_DAYS == SPEC_LOAN_TERM_DAYS


def test_hall_hours_and_session_parameters_match_the_spec_table():  # GRM-02, GRM-03, LOAN-11, DEC-10
    assert loan.HALL_OPENING == SPEC_HALL_OPENING
    assert loan.HALL_CLOSING == SPEC_HALL_CLOSING
    assert grimoire.LATEST_START == SPEC_LATEST_SESSION_START
    assert grimoire.SESSION_LENGTH == SPEC_SESSION_LENGTH
    # The two places that state the opening time (loans and sessions) must not drift apart,
    # and the latest start must be exactly one session length before closing (DEC-10).
    assert grimoire.OPENING == loan.HALL_OPENING
    closing = on_test_day(grimoire.LATEST_START) + grimoire.SESSION_LENGTH
    assert closing.time() == loan.HALL_CLOSING


# --- 2. INTEGRATION SPEC CHECK (CC-04) -----------------------------------------

def test_session_started_at_noon_ends_at_three_in_the_afternoon(client, db):  # CC-04, GRM-02
    starts_at = on_test_day(time(12, 0, 0))
    ends_at = on_test_day(time(15, 0, 0))
    mage = make_reader(db, "mage", starts_at)

    response = start_session(client, mage, make_grimoire(db).id)

    assert response.status_code == 201
    body = response.json()
    assert body["started_at"] == starts_at.isoformat()
    assert body["ends_at"] == ends_at.isoformat()
