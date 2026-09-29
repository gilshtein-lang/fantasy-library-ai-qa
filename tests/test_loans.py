from datetime import date, datetime, time, timedelta

import pytest
from jsonschema import validate
from openapi_spec_validator import validate as validate_openapi

from app.main import app
from app.models import Loan
from app.rules.loan import HALL_CLOSING, HALL_OPENING, LEVEL_LIMITS, LOAN_TERM_DAYS

from .conftest import (
    CONTRACT,
    NONEXISTENT_ITEM_ID,
    OUTSIDE_HALL_HOURS,
    TEST_DAY,
    WITHIN_HALL_HOURS,
    age_loan_past_due,
    assert_error_response,
    borrow,
    make_book,
    make_grimoire,
    make_librarian,
    make_reader,
    return_loan,
    make_overdue_reader,
    schema_for,
    start_session,
)


def borrow_schema(status_code: int) -> dict:
    return schema_for("/me/loans", "post", status_code)


def return_schema(status_code: int) -> dict:
    return schema_for("/me/loans/{loan_id}/return", "post", status_code)


def assert_borrowed(response, db) -> dict:
    assert response.status_code == 201
    body = response.json()
    validate(body, borrow_schema(201))
    assert "returned_at" not in body
    return body


def assert_rejected(response, status_code: int, db, expected_fragment: str | None = None, *, existing_loans: int = 0) -> None:
    assert_error_response(response, status_code, "/me/loans", "post", expected_fragment=expected_fragment)
    assert db.query(Loan).count() == existing_loans  # the rejection created nothing


def test_contract_is_valid_openapi():
    validate_openapi(CONTRACT)


# --- LOAN-01, LOAN-04, LOAN-05: happy path, due date per level ---------------


@pytest.mark.parametrize("level", ["apprentice", "mage", "archmage"])
def test_borrow_sets_due_date_from_the_readers_level(client, db, level):  # LOAN-04
    reader = make_reader(db, level, WITHIN_HALL_HOURS)
    book = make_book(db)

    response = borrow(client, reader, book.id)

    body = assert_borrowed(response, db)
    assert body["borrowed_at"] == WITHIN_HALL_HOURS.isoformat()
    assert body["due_at"] == (TEST_DAY + timedelta(days=LOAN_TERM_DAYS[level])).isoformat()
    stored = db.query(Loan).filter_by(id=body["loan_id"]).one()
    assert stored.reader_id == reader.id
    assert stored.item_id == book.id
    assert stored.returned_at is None


@pytest.mark.parametrize(
    "borrowed_on, level, expected_due",
    [
        pytest.param(date(2026, 12, 25), "archmage", date(2027, 1, 15), id="CC-31 year boundary"),
        pytest.param(date(2028, 2, 25), "apprentice", date(2028, 3, 3), id="CC-32 leap day, leap year"),
        pytest.param(date(2027, 2, 25), "apprentice", date(2027, 3, 4), id="CC-32 leap day, non-leap year"),
    ],
)
def test_due_date_across_calendar_boundaries(client, db, borrowed_on, level, expected_due):  # CC-31, CC-32
    reader = make_reader(db, level, datetime.combine(borrowed_on, time(11, 0, 0)))
    book = make_book(db)

    response = borrow(client, reader, book.id)

    body = assert_borrowed(response, db)
    assert body["due_at"] == expected_due.isoformat()


# --- AUTH-05: only a reader may borrow or return -----------------------------


def test_librarian_cannot_borrow_a_book(client, db):
    librarian = make_librarian(db, clock_time=WITHIN_HALL_HOURS)
    book = make_book(db)

    response = borrow(client, librarian, book.id)

    assert_rejected(response, 403, db, "readers")


def test_librarian_cannot_return_a_book(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    librarian = make_librarian(db, clock_time=WITHIN_HALL_HOURS)
    book = make_book(db)
    loan = assert_borrowed(borrow(client, reader, book.id), db)

    response = return_loan(client, librarian, loan["loan_id"])

    assert response.status_code == 403
    body = response.json()
    validate(body, return_schema(403))
    assert "readers" in body["detail"]


# --- LOAN-03: a grimoire cannot be borrowed ----------------------------------


def test_grimoire_cannot_be_borrowed(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire = make_grimoire(db)

    response = borrow(client, reader, grimoire.id)

    assert response.status_code == 404
    validate(response.json(), borrow_schema(404))
    assert db.query(Loan).count() == 0


def test_borrow_nonexistent_item_is_rejected(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)

    response = borrow(client, reader, 999999)

    assert response.status_code == 404
    validate(response.json(), borrow_schema(404))


# --- DEC-51: order of checks --------------------------------------------------


def test_overdue_reader_rejected_even_for_a_nonexistent_item(client, db):
    overdue = make_overdue_reader(client, db)

    response = borrow(client, overdue, NONEXISTENT_ITEM_ID)

    assert response.status_code == 404  # the item is checked before the block


def test_overdue_reader_rejected_even_outside_hall_hours(client, db):
    overdue = make_overdue_reader(client, db, clock_time=OUTSIDE_HALL_HOURS)

    response = borrow(client, overdue, make_book(db).id)

    assert_rejected(response, 403, db, "overdue", existing_loans=1)  # not 409 (closed)


def test_overdue_reader_rejected_even_when_also_a_duplicate(client, db):
    # Both loans are made before either is aged: once the reader is overdue, the block
    # check would reject any further setup borrow too, same as the one under test.
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    duplicated_book = make_book(db)
    borrow(client, reader, duplicated_book.id)
    overdue_loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, overdue_loan["loan_id"], days_past_due=1)

    response = borrow(client, reader, duplicated_book.id)

    assert_rejected(response, 403, db, "overdue", existing_loans=2)  # not 409 (duplicate)


def test_overdue_reader_rejected_even_when_also_at_the_limit(client, db):
    reader = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    at_the_limit = [borrow(client, reader, make_book(db).id).json() for _ in range(LEVEL_LIMITS["apprentice"])]
    age_loan_past_due(db, at_the_limit[-1]["loan_id"], days_past_due=1)

    response = borrow(client, reader, make_book(db).id)

    assert_rejected(response, 403, db, "overdue", existing_loans=LEVEL_LIMITS["apprentice"])  # not 409 (limit)


def test_hours_rejected_even_when_also_a_duplicate(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = make_book(db)
    borrow(client, reader, book.id)
    reader.clock_time = OUTSIDE_HALL_HOURS
    db.commit()

    response = borrow(client, reader, book.id)

    assert_rejected(response, 409, db, "closed", existing_loans=1)  # not 409 (duplicate)


def test_hours_rejected_even_when_also_at_the_limit(client, db):
    reader = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    for _ in range(LEVEL_LIMITS["apprentice"]):
        borrow(client, reader, make_book(db).id)
    reader.clock_time = OUTSIDE_HALL_HOURS
    db.commit()

    response = borrow(client, reader, make_book(db).id)

    assert_rejected(response, 409, db, "closed", existing_loans=LEVEL_LIMITS["apprentice"])  # not 409 (limit)


def test_hours_rejected_even_when_no_copy_is_available(client, db):
    apprentice_a = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    apprentice_b = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    book = make_book(db)  # 2 copies
    borrow(client, apprentice_a, book.id)
    borrow(client, apprentice_b, book.id)
    reader = make_reader(db, "apprentice", OUTSIDE_HALL_HOURS)

    response = borrow(client, reader, book.id)

    assert_rejected(response, 409, db, "closed", existing_loans=2)  # not 409 (no copy)


# --- LOAN-11: hall hours ------------------------------------------------------


@pytest.mark.parametrize(
    "moment, accepted",
    [
        pytest.param(datetime.combine(TEST_DAY, HALL_OPENING) - timedelta(seconds=1), False, id="one second before opening"),
        pytest.param(datetime.combine(TEST_DAY, HALL_OPENING), True, id="opening"),
        pytest.param(datetime.combine(TEST_DAY, HALL_CLOSING) - timedelta(seconds=1), True, id="one second before closing"),
        pytest.param(datetime.combine(TEST_DAY, HALL_CLOSING), False, id="closing"),
    ],
)
def test_borrow_hall_hours_boundaries(client, db, moment, accepted):  # LOAN-11
    reader = make_reader(db, "mage", moment)
    book = make_book(db)

    response = borrow(client, reader, book.id)

    if accepted:
        assert_borrowed(response, db)
    else:
        assert_rejected(response, 409, db, "hall hours")


# --- LOAN-12: no two copies of the same book at once -------------------------


def test_borrow_rejected_when_reader_already_has_a_copy_of_the_book(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = make_book(db)
    borrow(client, reader, book.id)

    response = borrow(client, reader, book.id)

    assert_rejected(response, 409, db, "already have a copy", existing_loans=1)


def test_borrow_a_different_book_is_unaffected_by_an_existing_loan(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    first_book = make_book(db)
    second_book = make_book(db)
    borrow(client, reader, first_book.id)

    response = borrow(client, reader, second_book.id)

    assert_borrowed(response, db)


# --- LOAN-13: no copy available -----------------------------------------------


def test_borrow_rejected_when_no_copy_is_available(client, db):  # book has 2 copies
    book = make_book(db)
    first_reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    second_reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    borrow(client, first_reader, book.id)
    borrow(client, second_reader, book.id)

    third_reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    response = borrow(client, third_reader, book.id)

    assert_rejected(response, 409, db, "All copies", existing_loans=2)


def test_borrow_succeeds_again_after_a_copy_is_returned(client, db):
    book = make_book(db)
    first_reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    second_reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    first_loan = assert_borrowed(borrow(client, first_reader, book.id), db)
    borrow(client, second_reader, book.id)
    return_loan(client, first_reader, first_loan["loan_id"])

    third_reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    response = borrow(client, third_reader, book.id)

    assert_borrowed(response, db)


# --- LOAN-02: the level limit, for every level (CC-20, CC-21, CC-22) ---------


@pytest.mark.parametrize("level", ["apprentice", "mage", "archmage"])
def test_borrow_succeeds_at_limit_minus_one(client, db, level):
    reader = make_reader(db, level, WITHIN_HALL_HOURS)
    limit = LEVEL_LIMITS[level]
    for _ in range(limit - 1):
        borrow(client, reader, make_book(db).id)

    response = borrow(client, reader, make_book(db).id)  # reaching the limit itself

    assert_borrowed(response, db)


@pytest.mark.parametrize("level", ["apprentice", "mage", "archmage"])
def test_borrow_rejected_exactly_at_the_limit(client, db, level):
    reader = make_reader(db, level, WITHIN_HALL_HOURS)
    limit = LEVEL_LIMITS[level]
    for _ in range(limit):
        borrow(client, reader, make_book(db).id)

    response = borrow(client, reader, make_book(db).id)

    assert_rejected(response, 409, db, f"limit of {limit}", existing_loans=limit)


def test_limit_recovers_after_returning_a_book(client, db):  # CC-23
    apprentice = make_reader(db, "apprentice", WITHIN_HALL_HOURS)  # limit 2
    first_loan = assert_borrowed(borrow(client, apprentice, make_book(db).id), db)
    borrow(client, apprentice, make_book(db).id)  # now at the limit
    return_loan(client, apprentice, first_loan["loan_id"])  # back to limit - 1

    response = borrow(client, apprentice, make_book(db).id)

    assert_borrowed(response, db)


# --- GRM-09: a grimoire session doesn't count toward the book limit -----------


def test_reader_at_the_book_limit_can_still_start_a_grimoire_session(client, db):
    apprentice = make_reader(db, "apprentice", WITHIN_HALL_HOURS)  # limit 2, level too low anyway
    mage = make_reader(db, "mage", WITHIN_HALL_HOURS)  # limit 5, and allowed to start a session
    for _ in range(LEVEL_LIMITS["mage"]):
        assert borrow(client, mage, make_book(db).id).status_code == 201

    response = start_session(client, mage, make_grimoire(db).id)

    assert response.status_code == 201


def test_reader_with_an_active_session_can_still_borrow_up_to_the_full_limit(client, db):
    mage = make_reader(db, "mage", WITHIN_HALL_HOURS)  # limit 5
    start_session(client, mage, make_grimoire(db).id)

    for _ in range(LEVEL_LIMITS["mage"]):
        assert borrow(client, mage, make_book(db).id).status_code == 201

    response = borrow(client, mage, make_book(db).id)  # one more: now over the limit
    assert_error_response(response, 409, "/me/loans", "post", expected_fragment="limit")


# --- Rule order among the 409-family checks (duplicate, limit, availability) -


def test_duplicate_is_reported_even_when_also_at_the_limit(client, db):
    apprentice = make_reader(db, "apprentice", WITHIN_HALL_HOURS)  # limit 2
    already_on_loan = make_book(db)
    borrow(client, apprentice, already_on_loan.id)
    borrow(client, apprentice, make_book(db).id)  # now at the limit (2 loans)

    response = borrow(client, apprentice, already_on_loan.id)  # both duplicate and at-limit are true

    assert_rejected(response, 409, db, "already have a copy", existing_loans=2)


def test_limit_is_reported_even_when_no_copy_is_available(client, db):
    apprentice = make_reader(db, "apprentice", WITHIN_HALL_HOURS)  # limit 2
    borrow(client, apprentice, make_book(db).id)
    borrow(client, apprentice, make_book(db).id)  # now at the limit

    scarce_book = make_book(db)  # 2 copies
    borrow(client, make_reader(db, "mage", WITHIN_HALL_HOURS), scarce_book.id)
    borrow(client, make_reader(db, "mage", WITHIN_HALL_HOURS), scarce_book.id)  # 0 copies left

    response = borrow(client, apprentice, scarce_book.id)  # both at-limit and no-copy are true

    assert_rejected(response, 409, db, "limit of 2", existing_loans=4)


# --- LOAN-06, LOAN-07: returning ----------------------------------------------


def test_return_makes_the_copy_available_again(client, db):  # LOAN-06
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = make_book(db)
    loan = assert_borrowed(borrow(client, reader, book.id), db)

    response = return_loan(client, reader, loan["loan_id"])

    assert response.status_code == 200
    body = response.json()
    validate(body, return_schema(200))
    assert body["returned_at"] == WITHIN_HALL_HOURS.isoformat()
    stored = db.query(Loan).filter_by(id=loan["loan_id"]).one()
    assert stored.returned_at == WITHIN_HALL_HOURS


def test_returning_someone_elses_loan_is_rejected(client, db):  # LOAN-07, AUTH-06
    owner = make_reader(db, "mage", WITHIN_HALL_HOURS)
    someone_else = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = make_book(db)
    loan = assert_borrowed(borrow(client, owner, book.id), db)

    response = return_loan(client, someone_else, loan["loan_id"])

    assert response.status_code == 404
    validate(response.json(), return_schema(404))
    stored = db.query(Loan).filter_by(id=loan["loan_id"]).one()
    assert stored.returned_at is None  # untouched


def test_returning_a_nonexistent_loan_is_rejected(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)

    response = return_loan(client, reader, 999999)

    assert response.status_code == 404
    validate(response.json(), return_schema(404))


def test_returning_an_already_returned_loan_is_rejected(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = make_book(db)
    loan = assert_borrowed(borrow(client, reader, book.id), db)
    return_loan(client, reader, loan["loan_id"])

    response = return_loan(client, reader, loan["loan_id"])

    assert response.status_code == 404
    validate(response.json(), return_schema(404))


def test_returning_with_an_out_of_range_loan_id_is_rejected(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)

    response = return_loan(client, reader, 0)

    assert response.status_code == 422
    validate(response.json(), return_schema(422))


# --- LOAN-08: returning is unrestricted by hours or block --------------------


def test_return_allowed_outside_hall_hours(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = make_book(db)
    loan = assert_borrowed(borrow(client, reader, book.id), db)

    reader.clock_time = datetime.combine(TEST_DAY, time(23, 0, 0))
    db.commit()
    response = return_loan(client, reader, loan["loan_id"])

    assert response.status_code == 200


# --- LOAN-09: no endpoint renews or extends a loan ----------------------------


def test_no_endpoint_renews_or_extends_a_loan():
    suspect_words = ("renew", "extend", "prolong")
    loan_paths = {path: methods for path, methods in app.openapi()["paths"].items() if "loans" in path}

    assert loan_paths, "expected at least the borrow/return paths to exist"
    assert set(loan_paths) == {"/me/loans", "/me/loans/{loan_id}/return"}
    for path, methods in loan_paths.items():
        assert set(methods) == {"post"}, f"unexpected method on {path}: only POST is allowed"
        assert not any(word in path.lower() for word in suspect_words)
