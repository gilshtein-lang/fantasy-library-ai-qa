"""Attempts to act on behalf of another reader (AUTH-06, CC-46, CC-47).

A request sending someone else's reader_id in the body is rejected with 422,
no records are created for either reader, and the item/grimoire remains fully free.
A reader_id sent in query parameters is completely ignored.
Every test names a REAL second reader, so "unknown field" cannot be mistaken for "unknown user".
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

ENDPOINTS = [
    ("loan", "CC-46", "/me/loans", make_book, Loan),
    ("session", "CC-47", "/me/sessions", make_grimoire, GrimoireSession),
]


def _cases(variant: str):
    return [
        pytest.param(path, make_target, model, id=f"{name}-{variant} {cc}")
        for name, cc, path, make_target, model in ENDPOINTS
    ]


@pytest.mark.parametrize("path, make_target, model", _cases("body"))
def test_acting_for_another_reader_in_body_is_rejected(client, db, path, make_target, model):  # AUTH-06, CC-46, CC-47
    acting = make_reader(db, "mage", WITHIN_HALL_HOURS)
    victim = make_reader(db, "mage", WITHIN_HALL_HOURS)
    target = make_target(db)

    response = client.post(
        path,
        json={"item_id": target.id, "reader_id": victim.id},
        headers={"Authorization": f"Bearer {login(client, acting)}"},
    )

    assert_validation_error(response, path, "post", field="reader_id")
    assert db.query(model).count() == 0  # not quietly booked to the acting reader either
    assert db.query(model).filter(model.reader_id.in_([acting.id, victim.id])).count() == 0


def test_grimoire_remains_free_for_victim_after_failed_impersonation(client, db):  # AUTH-06, CC-47
    """After the rejected impersonation the victim can start a session on that grimoire:
    "stays free" is checked by using it, and it proves the scenario itself works."""
    acting = make_reader(db, "mage", WITHIN_HALL_HOURS)
    victim = make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire = make_grimoire(db)

    refused = client.post(
        "/me/sessions",
        json={"item_id": grimoire.id, "reader_id": victim.id},
        headers={"Authorization": f"Bearer {login(client, acting)}"},
    )

    assert_validation_error(refused, "/me/sessions", "post", field="reader_id")  # refused for the reason under test
    assert start_session(client, victim, grimoire.id).status_code == 201


@pytest.mark.parametrize("path, make_target, model", _cases("query"))
def test_reader_id_in_query_string_is_ignored(client, db, path, make_target, model):  # AUTH-06, CC-46, CC-47
    acting = make_reader(db, "mage", WITHIN_HALL_HOURS)
    victim = make_reader(db, "mage", WITHIN_HALL_HOURS)
    target = make_target(db)

    client.post(
        path,
        params={"reader_id": victim.id},
        json={"item_id": target.id},
        headers={"Authorization": f"Bearer {login(client, acting)}"},
    )

    assert db.query(model).filter_by(reader_id=victim.id).count() == 0
    assert db.query(model).filter_by(reader_id=acting.id).count() == 1  # the request went through, for the acting reader
