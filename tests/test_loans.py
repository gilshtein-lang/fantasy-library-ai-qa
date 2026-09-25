from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest
import yaml
from jsonschema import validate
from openapi_spec_validator import validate as validate_openapi

from app.models import Loan

from .conftest import (
    TEST_DAY,
    borrow,
    make_book,
    make_grimoire,
    make_librarian,
    make_reader,
    resolve_schema_ref,
    return_loan,
)

CONTRACT = yaml.safe_load((Path(__file__).parent.parent / "openapi.yaml").read_text())
LOANS_RESPONSES = CONTRACT["paths"]["/me/loans"]["post"]["responses"]
RETURN_RESPONSES = CONTRACT["paths"]["/me/loans/{loan_id}/return"]["post"]["responses"]

WITHIN_HALL_HOURS = datetime.combine(TEST_DAY, time(11, 0, 0))


def _resolve(schema: dict) -> dict:
    return resolve_schema_ref(CONTRACT, schema)


def borrow_schema(status_code: int) -> dict:
    return _resolve(LOANS_RESPONSES[str(status_code)]["content"]["application/json"]["schema"])


def return_schema(status_code: int) -> dict:
    return _resolve(RETURN_RESPONSES[str(status_code)]["content"]["application/json"]["schema"])


def assert_borrowed(response, db) -> dict:
    assert response.status_code == 201
    body = response.json()
    validate(body, borrow_schema(201))
    assert "returned_at" not in body
    return body


def assert_rejected(response, status_code: int, db, *, existing_loans: int = 0) -> None:
    assert response.status_code == status_code
    body = response.json()
    validate(body, borrow_schema(status_code))
    assert "detail" in body
    assert db.query(Loan).count() == existing_loans  # the rejection created nothing


def test_contract_is_valid_openapi():
    validate_openapi(CONTRACT)


# --- LOAN-01, LOAN-04, LOAN-05: happy path, due date per level ---------------


@pytest.mark.parametrize(
    "level, term_days",
    [
        pytest.param("apprentice", 7, id="apprentice 7 days"),
        pytest.param("mage", 14, id="mage 14 days"),
        pytest.param("archmage", 21, id="archmage 21 days"),
    ],
)
def test_borrow_sets_due_date_from_the_readers_level(client, db, level, term_days):  # LOAN-04
    reader = make_reader(db, level, WITHIN_HALL_HOURS)
    book = make_book(db)

    response = borrow(client, reader, book.id)

    body = assert_borrowed(response, db)
    assert body["borrowed_at"] == WITHIN_HALL_HOURS.isoformat()
    assert body["due_at"] == (TEST_DAY + timedelta(days=term_days)).isoformat()
    stored = db.query(Loan).filter_by(id=body["loan_id"]).one()
    assert stored.reader_id == reader.id
    assert stored.item_id == book.id
    assert stored.returned_at is None


# --- AUTH-05: only a reader may borrow or return -----------------------------


def test_librarian_cannot_borrow_a_book(client, db):
    librarian = make_librarian(db, clock_time=WITHIN_HALL_HOURS)
    book = make_book(db)

    response = borrow(client, librarian, book.id)

    assert_rejected(response, 403, db)


def test_librarian_cannot_return_a_book(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    librarian = make_librarian(db, clock_time=WITHIN_HALL_HOURS)
    book = make_book(db)
    loan = assert_borrowed(borrow(client, reader, book.id), db)

    response = return_loan(client, librarian, loan["loan_id"])

    assert response.status_code == 403
    validate(response.json(), return_schema(403))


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


# --- LOAN-11: hall hours ------------------------------------------------------


@pytest.mark.parametrize(
    "moment, accepted",
    [
        pytest.param(datetime.combine(TEST_DAY, time(9, 59, 59)), False, id="09:59:59 too early"),
        pytest.param(datetime.combine(TEST_DAY, time(10, 0, 0)), True, id="10:00:00 opening"),
        pytest.param(datetime.combine(TEST_DAY, time(19, 59, 59)), True, id="19:59:59 last moment"),
        pytest.param(datetime.combine(TEST_DAY, time(20, 0, 0)), False, id="20:00:00 closed"),
    ],
)
def test_borrow_hall_hours_boundaries(client, db, moment, accepted):  # LOAN-11
    reader = make_reader(db, "mage", moment)
    book = make_book(db)

    response = borrow(client, reader, book.id)

    if accepted:
        assert_borrowed(response, db)
    else:
        assert_rejected(response, 409, db)


# --- LOAN-12: no two copies of the same book at once -------------------------


def test_borrow_rejected_when_reader_already_has_a_copy_of_the_book(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = make_book(db)
    borrow(client, reader, book.id)

    response = borrow(client, reader, book.id)

    assert_rejected(response, 409, db, existing_loans=1)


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

    assert_rejected(response, 409, db, existing_loans=2)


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


# --- LOAN-02: the level limit --------------------------------------------------


def test_borrow_succeeds_at_limit_minus_one(client, db):  # apprentice limit is 2
    apprentice = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    already_on_loan = make_book(db)
    borrow(client, apprentice, already_on_loan.id)  # 1 on loan: limit - 1

    new_book = make_book(db)
    response = borrow(client, apprentice, new_book.id)

    assert_borrowed(response, db)


def test_borrow_rejected_exactly_at_the_limit(client, db):  # apprentice limit is 2
    apprentice = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    borrow(client, apprentice, make_book(db).id)
    borrow(client, apprentice, make_book(db).id)  # 2 on loan: at the limit

    response = borrow(client, apprentice, make_book(db).id)

    assert_rejected(response, 409, db, existing_loans=2)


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


# --- LOAN-08: returning is unrestricted by hours or block --------------------


def test_return_allowed_outside_hall_hours(client, db):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = make_book(db)
    loan = assert_borrowed(borrow(client, reader, book.id), db)

    reader.clock_time = datetime.combine(TEST_DAY, time(23, 0, 0))
    db.commit()
    response = return_loan(client, reader, loan["loan_id"])

    assert response.status_code == 200
