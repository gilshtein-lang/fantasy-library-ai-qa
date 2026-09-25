from datetime import datetime, timedelta
from pathlib import Path

import yaml
from jsonschema import validate

from app.models import Token, User
from app.security import hash_password

CONTRACT = yaml.safe_load((Path(__file__).parent.parent / "openapi.yaml").read_text())
SESSIONS_RESPONSES = CONTRACT["paths"]["/me/sessions"]["post"]["responses"]
LOGOUT_RESPONSES = CONTRACT["paths"]["/auth/logout"]["post"]["responses"]

VALID_ITEM_ID = 1  # satisfies StartSessionRequest validation; auth is rejected before it matters


def sessions_schema(status_code: int) -> dict:
    return SESSIONS_RESPONSES[str(status_code)]["content"]["application/json"]["schema"]


def logout_schema(status_code: int) -> dict:
    return LOGOUT_RESPONSES[str(status_code)]["content"]["application/json"]["schema"]


def make_user(db, login: str = "reader-auth", password: str = "test-password") -> User:
    user = User(login=login, password_hash=hash_password(password), role="reader", level="mage", clock_time=None)
    db.add(user)
    db.commit()
    return user


def get_token(client, user: User, password: str) -> str:
    response = client.post("/auth/login", json={"login": user.login, "password": password})
    assert response.status_code == 200, response.json()
    return response.json()["token"]


def assert_unauthenticated_for_sessions(response) -> None:
    """AUTH-04, AUTH-07, AUTH-08: every way to fail authentication looks the same at the boundary."""
    assert response.status_code == 401
    body = response.json()
    validate(body, sessions_schema(401))
    assert "detail" in body


def start_session_request(client, token: str | None):
    headers = {"Authorization": f"Bearer {token}"} if token is not None else {}
    return client.post("/me/sessions", json={"item_id": VALID_ITEM_ID}, headers=headers)


# --- AUTH-04: missing, malformed or unknown token ---------------------------


def test_request_without_a_token_is_rejected(client, db):
    response = start_session_request(client, token=None)

    assert_unauthenticated_for_sessions(response)


def test_request_with_malformed_authorization_header_is_rejected(client, db):
    response = client.post(
        "/me/sessions",
        json={"item_id": VALID_ITEM_ID},
        headers={"Authorization": "just-a-token-no-bearer-scheme"},
    )

    assert_unauthenticated_for_sessions(response)


def test_request_with_unknown_token_is_rejected(client, db):
    response = start_session_request(client, token="this-token-was-never-issued")

    assert_unauthenticated_for_sessions(response)


def test_logout_without_a_token_is_rejected(client, db):  # AUTH-04 applies to /auth/logout too
    response = client.post("/auth/logout")

    assert response.status_code == 401
    validate(response.json(), logout_schema(401))


# --- AUTH-07: token invalid after logout -------------------------------------


def test_token_is_rejected_after_logout(client, db):
    password = "test-password"
    user = make_user(db, password=password)
    token = get_token(client, user, password)

    logout_response = client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout_response.status_code == 204
    assert db.query(Token).filter_by(token=token).count() == 0  # the row is gone, not just marked

    reuse = start_session_request(client, token=token)

    assert_unauthenticated_for_sessions(reuse)


# --- AUTH-08: expired token ---------------------------------------------------


def test_expired_token_is_rejected(client, db):
    password = "test-password"
    user = make_user(db, password=password)
    token = get_token(client, user, password)

    stored = db.query(Token).filter_by(token=token).one()
    stored.expires_at = datetime.now() - timedelta(seconds=1)  # artificially aged, past expiry
    db.commit()

    response = start_session_request(client, token=token)

    assert_unauthenticated_for_sessions(response)


def test_token_still_valid_one_second_before_expiry(client, db):  # AUTH-08 boundary
    password = "test-password"
    user = make_user(db, password=password)
    token = get_token(client, user, password)

    stored = db.query(Token).filter_by(token=token).one()
    stored.expires_at = datetime.now() + timedelta(seconds=1)
    db.commit()

    response = start_session_request(client, token=token)

    # Auth must pass here; what happens next is governed by unrelated rules
    # (no grimoire with id=1 exists in this test, hence 404, not 401).
    assert response.status_code != 401
