from datetime import date, datetime, timedelta

import pytest
from jsonschema import validate

from app.models import Loan
from app.routers.catalog import COPIES_BY_KIND
from app.rules.loan import HALL_CLOSING, HALL_OPENING, LEVEL_LIMITS, LOAN_TERM_DAYS

from .conftest import (
    NONEXISTENT_ITEM_ID,
    NONEXISTENT_LOAN_ID,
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
    make_librarian,
    make_overdue_reader,
    make_reader,
    on_test_day,
    rejection_asserter,
    return_loan,
    schema_getter,
    start_session,
)

borrow_schema = schema_getter("/me/loans", "post")
return_schema = schema_getter("/me/loans/{loan_id}/return", "post")
assert_rejected = rejection_asserter("/me/loans", Loan)


def assert_borrowed(response, db) -> dict:
    assert response.status_code == 201
    body = response.json()
    validate(body, borrow_schema(201))
    assert "returned_at" not in body
    return body


# --- 1. HAPPY PATH & DUE DATE CALCULATION -------------------------------------

@pytest.mark.parametrize(
    "level, borrowed_on, expected_due",
    [
        pytest.param("apprentice", TEST_DAY, TEST_DAY + timedelta(days=LOAN_TERM_DAYS["apprentice"]), id="LOAN-04 apprentice"),
        pytest.param("mage", TEST_DAY, TEST_DAY + timedelta(days=LOAN_TERM_DAYS["mage"]), id="LOAN-04 mage"),
        pytest.param("archmage", TEST_DAY, TEST_DAY + timedelta(days=LOAN_TERM_DAYS["archmage"]), id="LOAN-04 archmage"),
        pytest.param(YEAR_BOUNDARY_LEVEL, YEAR_BOUNDARY_BORROWED_ON, YEAR_BOUNDARY_DUE_ON, id="CC-31 year boundary"),
        pytest.param("apprentice", date(2028, 2, 25), date(2028, 3, 3), id="CC-32 leap day leap year"),
        pytest.param("apprentice", date(2027, 2, 25), date(2027, 3, 4), id="CC-32 leap day non-leap year"),
    ],
)
def test_borrow_success_and_due_dates(client, db, level, borrowed_on, expected_due):  # LOAN-01, LOAN-04, LOAN-05, CC-31, CC-32
    clock_time = datetime.combine(borrowed_on, WITHIN_HALL_HOURS.time())
    reader = make_reader(db, level, clock_time)
    book = make_book(db)

    response = borrow(client, reader, book.id)

    body = assert_borrowed(response, db)
    assert body["due_at"] == expected_due.isoformat()
    if borrowed_on == TEST_DAY:
        assert body["borrowed_at"] == WITHIN_HALL_HOURS.isoformat()
        stored = db.query(Loan).filter_by(id=body["loan_id"]).one()
        assert stored.reader_id == reader.id
        assert stored.item_id == book.id
        assert stored.returned_at is None


# --- 2. AUTH & ROLE RESTRICTIONS ----------------------------------------------

@pytest.mark.parametrize(
    "item_id_factory, expected_status, fragment",
    [
        (lambda db: make_book(db).id, 403, "readers"),
        (lambda db: NONEXISTENT_ITEM_ID, 403, "readers"),  # DEC-51: Role before item lookup
    ],
)
def test_librarian_cannot_borrow(client, db, item_id_factory, expected_status, fragment):  # AUTH-05, CC-44, DEC-51
    librarian = make_librarian(db, clock_time=WITHIN_HALL_HOURS)
    item_id = item_id_factory(db)

    response = borrow(client, librarian, item_id)
    assert_rejected(response, expected_status, db, fragment)


# --- 3. BORROW REJECTIONS MATRIX (404, 409, ORDER OF CHECKS) -------------------

@pytest.mark.parametrize(
    "case_type, expected_status, expected_fragment, expected_existing",
    [
        ("grimoire", 404, None, 0),
        ("nonexistent_item", 404, None, 0),
        ("overdue_nonexistent", 404, None, 1),
        ("overdue_outside_hours", 403, "overdue", 1),
        ("overdue_and_duplicate", 403, "overdue", 2),
        ("overdue_and_limit", 403, "overdue", LEVEL_LIMITS["apprentice"]),
        ("hours_and_duplicate", 409, "closed", 1),
        ("hours_and_limit", 409, "closed", LEVEL_LIMITS["apprentice"]),
        ("hours_and_no_copy", 409, "closed", 2),
        ("duplicate_only", 409, "already have a copy", 1),
        ("no_copy_available", 409, "All copies", COPIES_BY_KIND["book"]),
        ("duplicate_and_limit", 409, "already have a copy", 2),
        ("limit_and_no_copy", 409, "limit of 2", 4),
        ("duplicate_and_no_copy", 409, "already have a copy", COPIES_BY_KIND["book"]),
    ],
)
def test_borrow_rejections_and_precedence(
    client, db, case_type, expected_status, expected_fragment, expected_existing
):  # LOAN-03, LOAN-10, LOAN-11, LOAN-12, LOAN-13, OVD-05, DEC-51
    if case_type == "grimoire":
        reader, item_id = make_reader(db, "mage", WITHIN_HALL_HOURS), make_grimoire(db).id
    elif case_type == "nonexistent_item":
        reader, item_id = make_reader(db, "mage", WITHIN_HALL_HOURS), NONEXISTENT_ITEM_ID
    elif case_type == "overdue_nonexistent":
        reader, item_id = make_overdue_reader(client, db), NONEXISTENT_ITEM_ID
    elif case_type == "overdue_outside_hours":
        reader, item_id = make_overdue_reader(client, db, clock_time=OUTSIDE_HALL_HOURS), make_book(db).id
    elif case_type == "overdue_and_duplicate":
        reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
        dup_book = make_book(db)
        borrow(client, reader, dup_book.id)
        overdue_loan = borrow(client, reader, make_book(db).id).json()
        age_loan_past_due(db, overdue_loan["loan_id"], days_past_due=1)
        item_id = dup_book.id
    elif case_type == "overdue_and_limit":
        reader = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
        at_limit = [borrow(client, reader, make_book(db).id).json() for _ in range(LEVEL_LIMITS["apprentice"])]
        age_loan_past_due(db, at_limit[-1]["loan_id"], days_past_due=1)
        item_id = make_book(db).id
    elif case_type == "hours_and_duplicate":
        reader, book = make_reader(db, "mage", WITHIN_HALL_HOURS), make_book(db)
        borrow(client, reader, book.id)
        reader.clock_time = OUTSIDE_HALL_HOURS
        db.commit()
        item_id = book.id
    elif case_type == "hours_and_limit":
        reader = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
        for _ in range(LEVEL_LIMITS["apprentice"]):
            borrow(client, reader, make_book(db).id)
        reader.clock_time = OUTSIDE_HALL_HOURS
        db.commit()
        item_id = make_book(db).id
    elif case_type == "hours_and_no_copy":
        app_a, app_b = make_reader(db, "apprentice", WITHIN_HALL_HOURS), make_reader(db, "apprentice", WITHIN_HALL_HOURS)
        book = make_book(db)
        borrow(client, app_a, book.id)
        borrow(client, app_b, book.id)
        reader = make_reader(db, "apprentice", OUTSIDE_HALL_HOURS)
        item_id = book.id
    elif case_type == "duplicate_only":
        reader, book = make_reader(db, "mage", WITHIN_HALL_HOURS), make_book(db)
        borrow(client, reader, book.id)
        item_id = book.id
    elif case_type == "no_copy_available":
        book = make_book(db)
        for _ in range(COPIES_BY_KIND["book"]):
            borrow(client, make_reader(db, "mage", WITHIN_HALL_HOURS), book.id)
        reader, item_id = make_reader(db, "mage", WITHIN_HALL_HOURS), book.id
    elif case_type == "duplicate_and_limit":
        reader = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
        dup_book = make_book(db)
        borrow(client, reader, dup_book.id)
        borrow(client, reader, make_book(db).id)
        item_id = dup_book.id
    elif case_type == "limit_and_no_copy":
        reader = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
        borrow(client, reader, make_book(db).id)
        borrow(client, reader, make_book(db).id)
        scarce = make_book(db)
        borrow(client, make_reader(db, "mage", WITHIN_HALL_HOURS), scarce.id)
        borrow(client, make_reader(db, "mage", WITHIN_HALL_HOURS), scarce.id)
        item_id = scarce.id
    elif case_type == "duplicate_and_no_copy":
        book = make_book(db)
        reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
        others = [make_reader(db, "mage", WITHIN_HALL_HOURS) for _ in range(COPIES_BY_KIND["book"] - 1)]
        for holder in [reader, *others]:
            borrow(client, holder, book.id)
        item_id = book.id

    response = borrow(client, reader, item_id)
    assert_rejected(response, expected_status, db, expected_fragment, existing=expected_existing)
    if case_type == "duplicate_and_no_copy":
        assert "All copies" not in response.json()["detail"]  # told about the duplicate, not about the stock


# --- 4. HALL HOURS BOUNDARIES -------------------------------------------------

@pytest.mark.parametrize(
    "moment, accepted",
    [
        (on_test_day(HALL_OPENING) - timedelta(seconds=1), False),
        (on_test_day(HALL_OPENING), True),
        (on_test_day(HALL_CLOSING) - timedelta(seconds=1), True),
        (on_test_day(HALL_CLOSING), False),
    ],
)
def test_borrow_hall_hours_boundaries(client, db, moment, accepted):  # LOAN-11, CC-24 to CC-27
    reader = make_reader(db, "mage", moment)
    book = make_book(db)

    response = borrow(client, reader, book.id)

    if accepted:
        assert_borrowed(response, db)
    else:
        assert_rejected(response, 409, db, "hall hours")


# --- 5. LEVEL LIMITS & RECOVERY -----------------------------------------------

@pytest.mark.parametrize("level", ["apprentice", "mage", "archmage"])
def test_borrow_level_limits(client, db, level):  # LOAN-02, CC-20, CC-21, CC-22
    reader = make_reader(db, level, WITHIN_HALL_HOURS)
    limit = LEVEL_LIMITS[level]

    # Borrow up to limit - 1
    for _ in range(limit - 1):
        borrow(client, reader, make_book(db).id)

    # Reaching limit
    response = borrow(client, reader, make_book(db).id)
    assert_borrowed(response, db)

    # Over limit
    response_over = borrow(client, reader, make_book(db).id)
    assert_rejected(response_over, 409, db, f"limit of {limit}", existing=limit)


def test_borrow_a_different_book_is_unaffected_by_an_existing_loan(client, db):  # LOAN-12
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    first_book, second_book = make_book(db), make_book(db)
    borrow(client, reader, first_book.id)

    response = borrow(client, reader, second_book.id)

    assert_borrowed(response, db)


def test_borrow_succeeds_again_after_a_copy_is_returned(client, db):  # LOAN-13
    book = make_book(db)
    first_reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    second_reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    first_loan = assert_borrowed(borrow(client, first_reader, book.id), db)
    borrow(client, second_reader, book.id)
    return_loan(client, first_reader, first_loan["loan_id"])

    response = borrow(client, make_reader(db, "mage", WITHIN_HALL_HOURS), book.id)

    assert_borrowed(response, db)


def test_limit_recovers_after_returning_a_book(client, db):  # CC-23
    apprentice = make_reader(db, "apprentice", WITHIN_HALL_HOURS)  # limit 2
    first_loan = assert_borrowed(borrow(client, apprentice, make_book(db).id), db)
    borrow(client, apprentice, make_book(db).id)  # now at the limit
    return_loan(client, apprentice, first_loan["loan_id"])  # back to limit - 1

    response = borrow(client, apprentice, make_book(db).id)

    assert_borrowed(response, db)


def test_reader_at_the_book_limit_can_still_start_a_grimoire_session(client, db):  # GRM-09
    mage = make_reader(db, "mage", WITHIN_HALL_HOURS)
    for _ in range(LEVEL_LIMITS["mage"]):
        assert borrow(client, mage, make_book(db).id).status_code == 201

    response = start_session(client, mage, make_grimoire(db).id)

    assert response.status_code == 201


def test_reader_with_an_active_session_can_still_borrow_up_to_the_full_limit(client, db):  # GRM-09
    mage = make_reader(db, "mage", WITHIN_HALL_HOURS)
    assert start_session(client, mage, make_grimoire(db).id).status_code == 201
    for _ in range(LEVEL_LIMITS["mage"]):
        assert borrow(client, mage, make_book(db).id).status_code == 201

    response = borrow(client, mage, make_book(db).id)  # one more: now over the limit

    assert_rejected(response, 409, db, "limit", existing=LEVEL_LIMITS["mage"])


# --- 6. RETURN LOANS FUNCTIONALITY --------------------------------------------

def test_return_loan_success(client, db):  # LOAN-06
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = assert_borrowed(borrow(client, reader, make_book(db).id), db)

    response = return_loan(client, reader, loan["loan_id"])

    assert response.status_code == 200
    body = response.json()
    validate(body, return_schema(200))
    assert body["returned_at"] == WITHIN_HALL_HOURS.isoformat()
    assert db.query(Loan).filter_by(id=loan["loan_id"]).one().returned_at == WITHIN_HALL_HOURS


def test_return_allowed_outside_hall_hours(client, db):  # LOAN-08
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan = assert_borrowed(borrow(client, reader, make_book(db).id), db)
    reader.clock_time = OUTSIDE_HALL_HOURS
    db.commit()

    response = return_loan(client, reader, loan["loan_id"])

    assert response.status_code == 200
    body = response.json()
    validate(body, return_schema(200))
    assert body["returned_at"] == OUTSIDE_HALL_HOURS.isoformat()
    assert db.query(Loan).filter_by(id=loan["loan_id"]).one().returned_at == OUTSIDE_HALL_HOURS


# --- 7. RETURN LOANS REJECTIONS -----------------------------------------------

@pytest.mark.parametrize(
    "user_type, loan_id_type, expected_status, expected_fragment",
    [
        ("librarian", "valid", 403, "readers"),
        ("someone_else", "valid", 404, None),
        ("owner", "nonexistent", 404, None),
        ("owner", "already_returned", 404, None),
        ("owner", "invalid_id_zero", 422, None),
    ],
)
def test_return_loan_rejections(
    client, db, user_type, loan_id_type, expected_status, expected_fragment
):  # LOAN-07, LOAN-10, AUTH-05, AUTH-06, CC-48
    owner = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = make_book(db)
    loan = assert_borrowed(borrow(client, owner, book.id), db)

    if user_type == "librarian":
        acting_user = make_librarian(db, clock_time=WITHIN_HALL_HOURS)
    elif user_type == "someone_else":
        acting_user = make_reader(db, "mage", WITHIN_HALL_HOURS)
    else:
        acting_user = owner

    if loan_id_type == "valid":
        target_loan_id = loan["loan_id"]
    elif loan_id_type == "nonexistent":
        target_loan_id = NONEXISTENT_LOAN_ID
    elif loan_id_type == "already_returned":
        target_loan_id = loan["loan_id"]
        return_loan(client, owner, target_loan_id)
    elif loan_id_type == "invalid_id_zero":
        target_loan_id = 0

    response = return_loan(client, acting_user, target_loan_id)

    assert_error_response(
        response, expected_status, "/me/loans/{loan_id}/return", "post", expected_fragment=expected_fragment
    )
    if expected_status in (403, 404) and loan_id_type != "already_returned":
        stored = db.query(Loan).filter_by(id=loan["loan_id"]).one()
        assert stored.returned_at is None