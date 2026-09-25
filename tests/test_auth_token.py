from datetime import datetime, timedelta
from pathlib import Path

import yaml
from jsonschema import validate

from app.models import Token

from .conftest import NONEXISTENT_ITEM_ID, login, make_reader

CONTRACT = yaml.safe_load((Path(__file__).parent.parent / "openapi.yaml").read_text())
SESSIONS_RESPONSES = CONTRACT["paths"]["/me/sessions"]["post"]["responses"]
LOGOUT_RESPONSES = CONTRACT["paths"]["/auth/logout"]["post"]["responses"]


def sessions_schema(status_code: int) -> dict:
    return SESSIONS_RESPONSES[str(status_code)]["content"]["application/json"]["schema"]


def logout_schema(status_code: int) -> dict:
    return LOGOUT_RESPONSES[str(status_code)]["content"]["application/json"]["schema"]


def assert_unauthenticated_for_sessions(response) -> None:
    """AUTH-04, AUTH-07, AUTH-08: every way to fail authentication looks the same at the boundary."""
    assert response.status_code == 401
    body = response.json()
    validate(body, sessions_schema(401))
    assert "detail" in body


def request_sessions_with_token(client, token: str | None):
    headers = {"Authorization": f"Bearer {token}"} if token is not None else {}
    return client.post("/me/sessions", json={"item_id": NONEXISTENT_ITEM_ID}, headers=headers)


# --- AUTH-04: missing, malformed or unknown token ---------------------------


def test_request_without_a_token_is_rejected(client, db):
    response = request_sessions_with_token(client, token=None)

    assert_unauthenticated_for_sessions(response)


def test_request_with_malformed_authorization_header_is_rejected(client, db):
    response = client.post(
        "/me/sessions",
        json={"item_id": NONEXISTENT_ITEM_ID},
        headers={"Authorization": "just-a-token-no-bearer-scheme"},
    )

    assert_unauthenticated_for_sessions(response)


def test_request_with_unknown_token_is_rejected(client, db):
    response = request_sessions_with_token(client, token="this-token-was-never-issued")

    assert_unauthenticated_for_sessions(response)


def test_logout_without_a_token_is_rejected(client, db):  # AUTH-04 applies to /auth/logout too
    response = client.post("/auth/logout")

    assert response.status_code == 401
    validate(response.json(), logout_schema(401))


# --- AUTH-07: token invalid after logout -------------------------------------


def test_token_is_rejected_after_logout(client, db):
    reader = make_reader(db)
    token = login(client, reader)

    logout_response = client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout_response.status_code == 204
    assert db.query(Token).filter_by(token=token).count() == 0  # the row is gone, not just marked

    reuse = request_sessions_with_token(client, token=token)

    assert_unauthenticated_for_sessions(reuse)


def test_logging_out_twice_with_the_same_token_is_rejected_the_second_time(client, db):
    reader = make_reader(db)
    token = login(client, reader)

    first = client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
    second = client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})

    assert first.status_code == 204
    assert second.status_code == 401
    validate(second.json(), logout_schema(401))


# --- AUTH-08: expired token ---------------------------------------------------


def test_expired_token_is_rejected(client, db):
    reader = make_reader(db)
    token = login(client, reader)

    stored = db.query(Token).filter_by(token=token).one()
    stored.expires_at = datetime.now() - timedelta(seconds=1)  # artificially aged, past expiry
    db.commit()

    response = request_sessions_with_token(client, token=token)

    assert_unauthenticated_for_sessions(response)


def test_token_still_valid_shortly_before_expiry(client, db):  # AUTH-08 boundary
    reader = make_reader(db)
    token = login(client, reader)

    stored = db.query(Token).filter_by(token=token).one()
    # A wide margin on purpose: AUTH-08 doesn't require second-level precision
    # like CLK-07 does, and a razor-thin margin here would make this test flaky
    # under a slow or loaded test runner.
    stored.expires_at = datetime.now() + timedelta(seconds=30)
    db.commit()

    response = request_sessions_with_token(client, token=token)

    # Auth must pass here; what happens next is governed by unrelated rules
    # (no grimoire with this id exists in this test, hence 404, not 401).
    assert response.status_code != 401
