from pathlib import Path

import yaml
from jsonschema import validate

from .conftest import login, make_book, make_grimoire, make_reader

CONTRACT = yaml.safe_load((Path(__file__).parent.parent / "openapi.yaml").read_text())
LOGIN_RESPONSES = CONTRACT["paths"]["/auth/login"]["post"]["responses"]
SESSIONS_RESPONSES = CONTRACT["paths"]["/me/sessions"]["post"]["responses"]
LOANS_RESPONSES = CONTRACT["paths"]["/me/loans"]["post"]["responses"]


def assert_validation_error(response, responses: dict) -> None:
    assert response.status_code == 422
    body = response.json()
    validate(body, responses["422"]["content"]["application/json"]["schema"])
    assert body["detail"]  # non-empty list of field errors


# --- /auth/login ---------------------------------------------------------------


def test_login_without_password_is_rejected(client, db):
    response = client.post("/auth/login", json={"login": "someone"})

    assert_validation_error(response, LOGIN_RESPONSES)


def test_login_with_an_unknown_field_is_rejected(client, db):
    response = client.post("/auth/login", json={"login": "someone", "password": "pw", "remember_me": True})

    assert_validation_error(response, LOGIN_RESPONSES)


# --- /me/sessions ----------------------------------------------------------


def test_start_session_without_item_id_is_rejected(client, db):
    reader = make_reader(db)
    token = login(client, reader)

    response = client.post("/me/sessions", json={}, headers={"Authorization": f"Bearer {token}"})

    assert_validation_error(response, SESSIONS_RESPONSES)


def test_start_session_with_item_id_below_minimum_is_rejected(client, db):
    reader = make_reader(db)
    token = login(client, reader)

    response = client.post("/me/sessions", json={"item_id": 0}, headers={"Authorization": f"Bearer {token}"})

    assert_validation_error(response, SESSIONS_RESPONSES)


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
        json={"item_id": grimoire.id, "reader_id": 999999},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert_validation_error(response, SESSIONS_RESPONSES)


# --- /me/loans ---------------------------------------------------------------


def test_borrow_without_item_id_is_rejected(client, db):
    reader = make_reader(db)
    token = login(client, reader)

    response = client.post("/me/loans", json={}, headers={"Authorization": f"Bearer {token}"})

    assert_validation_error(response, LOANS_RESPONSES)


def test_borrow_with_item_id_below_minimum_is_rejected(client, db):
    reader = make_reader(db)
    token = login(client, reader)

    response = client.post("/me/loans", json={"item_id": 0}, headers={"Authorization": f"Bearer {token}"})

    assert_validation_error(response, LOANS_RESPONSES)


def test_reader_id_in_loan_request_body_is_rejected(client, db):  # AUTH-06, CC-46
    """Same guarantee as test_reader_id_in_session_request_body_is_rejected, for /me/loans:
    a reader cannot borrow a book on behalf of another reader, because there is no field
    in the request for that at all."""
    reader = make_reader(db)
    book = make_book(db)
    token = login(client, reader)

    response = client.post(
        "/me/loans",
        json={"item_id": book.id, "reader_id": 999999},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert_validation_error(response, LOANS_RESPONSES)
