from pathlib import Path

import yaml
from jsonschema import validate

from .conftest import make_grimoire, make_reader

CONTRACT = yaml.safe_load((Path(__file__).parent.parent / "openapi.yaml").read_text())
LOGIN_RESPONSES = CONTRACT["paths"]["/auth/login"]["post"]["responses"]
SESSIONS_RESPONSES = CONTRACT["paths"]["/me/sessions"]["post"]["responses"]


def assert_validation_error(response) -> None:
    assert response.status_code == 422
    body = response.json()
    validate(body, LOGIN_RESPONSES["422"]["content"]["application/json"]["schema"])
    assert body["detail"]  # non-empty list of field errors


# --- /auth/login ---------------------------------------------------------------


def test_login_without_password_is_rejected(client, db):
    response = client.post("/auth/login", json={"login": "someone"})

    assert_validation_error(response)


def test_login_with_an_unknown_field_is_rejected(client, db):
    response = client.post("/auth/login", json={"login": "someone", "password": "pw", "remember_me": True})

    assert_validation_error(response)


# --- /me/sessions ----------------------------------------------------------


def test_start_session_without_item_id_is_rejected(client, db):
    reader = make_reader(db)
    token = client.post(
        "/auth/login", json={"login": reader.login, "password": reader.plain_password}
    ).json()["token"]

    response = client.post("/me/sessions", json={}, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 422
    validate(response.json(), SESSIONS_RESPONSES["422"]["content"]["application/json"]["schema"])


def test_start_session_with_item_id_below_minimum_is_rejected(client, db):
    reader = make_reader(db)
    token = client.post(
        "/auth/login", json={"login": reader.login, "password": reader.plain_password}
    ).json()["token"]

    response = client.post("/me/sessions", json={"item_id": 0}, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 422
    validate(response.json(), SESSIONS_RESPONSES["422"]["content"]["application/json"]["schema"])


def test_reader_id_in_request_body_is_rejected(client, db):  # AUTH-06
    """
    AUTH-06 (a reader can only act on their own account) holds by construction:
    the request has no field to name a different reader at all. This proves the
    guarantee actually holds, rather than just trusting the code comment that says so.
    """
    reader = make_reader(db)
    grimoire = make_grimoire(db)
    token = client.post(
        "/auth/login", json={"login": reader.login, "password": reader.plain_password}
    ).json()["token"]

    response = client.post(
        "/me/sessions",
        json={"item_id": grimoire.id, "reader_id": 999999},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422
    validate(response.json(), SESSIONS_RESPONSES["422"]["content"]["application/json"]["schema"])
