"""Request validation: every malformed request is refused with a contract-shaped 422.

`field=` makes each test prove which field the refusal points at, so it cannot pass for an
unrelated reason. AUTH-06 here is the construction guarantee (the request has no field that names
another reader); the checks against a REAL second reader are in test_acting_for_others.py.
"""

import pytest

from app.models import GrimoireSession, Loan

from .conftest import (
    NONEXISTENT_USER_ID,
    assert_validation_error,
    login,
    make_book,
    make_grimoire,
    make_librarian,
    make_reader,
)


# --- 1. /auth/login VALIDATION --------------------------------------------------

@pytest.mark.parametrize(
    "payload, field",
    [
        ({"login": "someone"}, "password"),  # Missing password
        ({"login": "someone", "password": "pw", "remember_me": True}, "remember_me"),  # Unknown field
    ],
)
def test_login_request_validation(client, payload, field):
    response = client.post("/auth/login", json=payload)

    assert_validation_error(response, "/auth/login", field=field)


# --- 2. /me/sessions VALIDATION (AUTH-06) --------------------------------------

@pytest.mark.parametrize(
    "payload_factory, field",
    [
        (lambda db: {}, "item_id"),  # Missing item_id
        (lambda db: {"item_id": 0}, "item_id"),  # item_id below minimum
        (lambda db: {"item_id": make_grimoire(db).id, "reader_id": NONEXISTENT_USER_ID}, "reader_id"),  # AUTH-06
    ],
)
def test_start_session_request_validation(client, db, payload_factory, field):
    reader = make_reader(db)
    token = login(client, reader)

    response = client.post(
        "/me/sessions",
        json=payload_factory(db),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert_validation_error(response, "/me/sessions", field=field)
    assert db.query(GrimoireSession).count() == 0


# --- 3. /me/loans VALIDATION (AUTH-06, CC-46) ----------------------------------

@pytest.mark.parametrize(
    "payload_factory, field",
    [
        (lambda db: {}, "item_id"),  # Missing item_id
        (lambda db: {"item_id": 0}, "item_id"),  # item_id below minimum
        (lambda db: {"item_id": make_book(db).id, "reader_id": NONEXISTENT_USER_ID}, "reader_id"),  # AUTH-06, CC-46
    ],
)
def test_borrow_request_validation(client, db, payload_factory, field):
    reader = make_reader(db)
    token = login(client, reader)

    response = client.post(
        "/me/loans",
        json=payload_factory(db),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert_validation_error(response, "/me/loans", field=field)
    assert db.query(Loan).count() == 0


# --- 4. /readers/{reader_id}/level VALIDATION (LVL-01, LVL-02) -----------------

@pytest.mark.parametrize(
    "payload",
    [
        {},  # LVL-02: Missing level
        {"level": "wizard"},  # LVL-01: Unknown level
    ],
)
def test_change_level_request_validation(client, db, payload):
    librarian = make_librarian(db)
    reader = make_reader(db)
    token = login(client, librarian)

    response = client.patch(
        f"/readers/{reader.id}/level",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )

    assert_validation_error(response, "/readers/{reader_id}/level", method="patch", field="level")


def test_change_level_with_reader_id_below_minimum_is_rejected(client, db):
    librarian = make_librarian(db)
    token = login(client, librarian)

    response = client.patch(
        "/readers/0/level",
        json={"level": "mage"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert_validation_error(response, "/readers/{reader_id}/level", method="patch", field="reader_id")


# --- 5. /items VALIDATION (CAT-01) ---------------------------------------------

@pytest.mark.parametrize(
    "method, path_format, payload, field",
    [
        ("post", "/items", {"title": "Mystery", "kind": "scroll"}, "kind"),  # CAT-01: Invalid kind
        ("post", "/items", {"kind": "book"}, "title"),  # Missing title
        ("post", "/items", {"title": "", "kind": "book"}, "title"),  # Empty title
        ("delete", "/items/0", None, "item_id"),  # item_id below minimum
    ],
)
def test_items_endpoint_validation(client, db, method, path_format, payload, field):
    librarian = make_librarian(db)
    token = login(client, librarian)
    headers = {"Authorization": f"Bearer {token}"}

    if method == "post":
        response = client.post(path_format, json=payload, headers=headers)
        schema_path = path_format
    else:
        response = client.delete(path_format, headers=headers)
        schema_path = "/items/{item_id}"

    assert_validation_error(response, schema_path, method=method, field=field)
