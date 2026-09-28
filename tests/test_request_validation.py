from jsonschema import validate

from app.models import GrimoireSession, Loan

from .conftest import (
    NONEXISTENT_USER_ID,
    login,
    make_book,
    make_grimoire,
    make_librarian,
    make_reader,
    schema_for,
)


def assert_validation_error(response, path: str, method: str = "post") -> None:
    assert response.status_code == 422
    body = response.json()
    validate(body, schema_for(path, method, 422))
    assert body["detail"]  # non-empty list of field errors


# --- /auth/login ---------------------------------------------------------------


def test_login_without_password_is_rejected(client, db):
    response = client.post("/auth/login", json={"login": "someone"})

    assert_validation_error(response, "/auth/login")


def test_login_with_an_unknown_field_is_rejected(client, db):
    response = client.post("/auth/login", json={"login": "someone", "password": "pw", "remember_me": True})

    assert_validation_error(response, "/auth/login")


# --- /me/sessions ----------------------------------------------------------


def test_start_session_without_item_id_is_rejected(client, db):
    reader = make_reader(db)
    token = login(client, reader)

    response = client.post("/me/sessions", json={}, headers={"Authorization": f"Bearer {token}"})

    assert_validation_error(response, "/me/sessions")


def test_start_session_with_item_id_below_minimum_is_rejected(client, db):
    reader = make_reader(db)
    token = login(client, reader)

    response = client.post("/me/sessions", json={"item_id": 0}, headers={"Authorization": f"Bearer {token}"})

    assert_validation_error(response, "/me/sessions")


def test_reader_id_in_session_request_body_is_rejected(client, db):  # AUTH-06
    """
    AUTH-06 (a reader can only act on their own account) holds by construction:
    the request has no field to name a different reader at all. This proves the
    guarantee actually holds, rather than just trusting the code comment that says so.
    """
    reader = make_reader(db)
    grimoire = make_grimoire(db)
    token = login(client, reader)

    response = client.post(
        "/me/sessions",
        json={"item_id": grimoire.id, "reader_id": NONEXISTENT_USER_ID},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert_validation_error(response, "/me/sessions")
    assert db.query(GrimoireSession).count() == 0


# --- /me/loans ---------------------------------------------------------------


def test_borrow_without_item_id_is_rejected(client, db):
    reader = make_reader(db)
    token = login(client, reader)

    response = client.post("/me/loans", json={}, headers={"Authorization": f"Bearer {token}"})

    assert_validation_error(response, "/me/loans")


def test_borrow_with_item_id_below_minimum_is_rejected(client, db):
    reader = make_reader(db)
    token = login(client, reader)

    response = client.post("/me/loans", json={"item_id": 0}, headers={"Authorization": f"Bearer {token}"})

    assert_validation_error(response, "/me/loans")


def test_reader_id_in_loan_request_body_is_rejected(client, db):  # AUTH-06, CC-46
    """Same guarantee as test_reader_id_in_session_request_body_is_rejected, for /me/loans:
    a reader cannot borrow a book on behalf of another reader, because there is no field
    in the request for that at all."""
    reader = make_reader(db)
    book = make_book(db)
    token = login(client, reader)

    response = client.post(
        "/me/loans",
        json={"item_id": book.id, "reader_id": NONEXISTENT_USER_ID},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert_validation_error(response, "/me/loans")
    assert db.query(Loan).count() == 0


# --- /readers/{reader_id}/level ------------------------------------------------


def test_change_level_without_level_field_is_rejected(client, db):  # LVL-02: level can't be unset
    librarian = make_librarian(db)
    reader = make_reader(db)
    token = login(client, librarian)

    response = client.patch(
        f"/readers/{reader.id}/level", json={}, headers={"Authorization": f"Bearer {token}"}
    )

    assert_validation_error(response, "/readers/{reader_id}/level", method="patch")


def test_change_level_with_an_unknown_value_is_rejected(client, db):  # LVL-01: exactly three levels
    librarian = make_librarian(db)
    reader = make_reader(db)
    token = login(client, librarian)

    response = client.patch(
        f"/readers/{reader.id}/level",
        json={"level": "wizard"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert_validation_error(response, "/readers/{reader_id}/level", method="patch")


def test_change_level_with_reader_id_below_minimum_is_rejected(client, db):
    librarian = make_librarian(db)
    token = login(client, librarian)

    response = client.patch(
        "/readers/0/level", json={"level": "mage"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert_validation_error(response, "/readers/{reader_id}/level", method="patch")


# --- /items ---------------------------------------------------------------------


def test_add_item_with_an_unknown_kind_is_rejected(client, db):  # CAT-01: an item is a book or a grimoire
    librarian = make_librarian(db)
    token = login(client, librarian)

    response = client.post(
        "/items", json={"title": "Mystery", "kind": "scroll"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert_validation_error(response, "/items")


def test_add_item_without_a_title_is_rejected(client, db):
    librarian = make_librarian(db)
    token = login(client, librarian)

    response = client.post("/items", json={"kind": "book"}, headers={"Authorization": f"Bearer {token}"})

    assert_validation_error(response, "/items")


def test_add_item_with_an_empty_title_is_rejected(client, db):
    librarian = make_librarian(db)
    token = login(client, librarian)

    response = client.post(
        "/items", json={"title": "", "kind": "book"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert_validation_error(response, "/items")


def test_remove_item_with_item_id_below_minimum_is_rejected(client, db):
    librarian = make_librarian(db)
    token = login(client, librarian)

    response = client.delete("/items/0", headers={"Authorization": f"Bearer {token}"})

    assert_validation_error(response, "/items/{item_id}", method="delete")
