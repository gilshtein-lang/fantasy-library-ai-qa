"""AUTH-06: a reader can only act on their own account (CC-46, CC-47).

The API has no field that names another reader, so the guarantee holds by construction
(DEC-50). The older tests in test_request_validation.py send a reader_id that belongs to
nobody, which cannot tell "rejected because the field is unknown" from "rejected because
the reader does not exist". These tests name a REAL second reader, so what they prove is
exactly the case in the critical-cases list: reader A tries to act for reader B, and B
ends up untouched.
"""

import pytest

from app.models import GrimoireSession, Loan

from .conftest import (
    WITHIN_HALL_HOURS,
    assert_validation_error,
    login,
    make_book,
    make_grimoire,
    make_reader,
    start_session,
)


def test_borrowing_for_another_real_reader_is_rejected_and_creates_nothing(client, db):  # CC-46
    acting = make_reader(db, "mage", WITHIN_HALL_HOURS)
    victim = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = make_book(db)
    token = login(client, acting)

    response = client.post(
        "/me/loans",
        json={"item_id": book.id, "reader_id": victim.id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert_validation_error(response, "/me/loans", field="reader_id")
    assert db.query(Loan).filter_by(reader_id=victim.id).count() == 0  # B has no new loan
    assert db.query(Loan).count() == 0  # and it was not quietly booked to A either


def test_starting_a_session_for_another_real_reader_is_rejected_and_the_grimoire_stays_free(client, db):  # CC-47
    acting = make_reader(db, "mage", WITHIN_HALL_HOURS)
    victim = make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire = make_grimoire(db)
    token = login(client, acting)

    response = client.post(
        "/me/sessions",
        json={"item_id": grimoire.id, "reader_id": victim.id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert_validation_error(response, "/me/sessions", field="reader_id")
    assert db.query(GrimoireSession).count() == 0
    # "The grimoire stays free" is checked by using it: the victim can start their own session.
    assert start_session(client, victim, grimoire.id).status_code == 201


@pytest.mark.parametrize(
    "path, model, make_target",
    [
        pytest.param("/me/loans", Loan, make_book, id="loan"),
        pytest.param("/me/sessions", GrimoireSession, make_grimoire, id="session"),
    ],
)
def test_reader_id_in_the_query_string_never_redirects_the_action_to_another_reader(
    client, db, path, model, make_target
):  # CC-46, CC-47 (the other place a caller could try to name someone)
    """The body is closed to unknown fields, the query string is not. Whatever the response,
    nothing may ever be created for the reader named there."""
    acting = make_reader(db, "mage", WITHIN_HALL_HOURS)
    victim = make_reader(db, "mage", WITHIN_HALL_HOURS)
    target = make_target(db)
    token = login(client, acting)

    client.post(
        path,
        params={"reader_id": victim.id},
        json={"item_id": target.id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert db.query(model).filter_by(reader_id=victim.id).count() == 0
    assert {row.reader_id for row in db.query(model).all()} <= {acting.id}
