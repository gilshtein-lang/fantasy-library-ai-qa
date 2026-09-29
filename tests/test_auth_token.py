from datetime import timedelta

import pytest
from jsonschema import validate

from app.clock import real_now
from app.models import Token
from app.routers.auth import DEFAULT_TOKEN_LIFETIME_MINUTES

from .conftest import (
    FAR_EAST_ZONE,
    NONEXISTENT_ITEM_ID,
    assert_error_response,
    login,
    make_reader,
    schema_for,
    use_time_zone,
)


def logout_schema(status_code: int) -> dict:
    return schema_for("/auth/logout", "post", status_code)


def assert_unauthenticated_for_sessions(response) -> None:
    """AUTH-04, AUTH-07, AUTH-08: every way to fail authentication looks the same at the boundary."""
    assert_error_response(response, 401, "/me/sessions", "post")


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
    stored.expires_at = real_now() - timedelta(seconds=1)  # artificially aged, past expiry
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
    stored.expires_at = real_now() + timedelta(seconds=30)
    db.commit()

    response = request_sessions_with_token(client, token=token)

    # Auth must pass here; what happens next is governed by unrelated rules
    # (no grimoire with this id exists in this test, hence 404, not 401).
    assert response.status_code != 401


# --- AUTH-08 with CLK-01 and CLK-05: the token's clock is the library's real time --


def test_token_lifetime_is_counted_in_the_library_time_zone(client, db, monkeypatch):  # AUTH-08, CLK-01, CLK-05
    use_time_zone(monkeypatch, FAR_EAST_ZONE)  # 14 hours away from any ordinary machine clock
    token = login(client, make_reader(db))

    stored = db.query(Token).filter_by(token=token).one()

    remaining = stored.expires_at - real_now()
    assert abs(remaining - timedelta(minutes=DEFAULT_TOKEN_LIFETIME_MINUTES)) <= timedelta(seconds=5)


def test_token_that_expired_a_second_ago_in_library_time_is_rejected(client, db, monkeypatch):  # AUTH-08, CLK-05
    use_time_zone(monkeypatch, FAR_EAST_ZONE)
    token = login(client, make_reader(db))
    stored = db.query(Token).filter_by(token=token).one()
    stored.expires_at = real_now() - timedelta(seconds=1)
    db.commit()

    response = request_sessions_with_token(client, token=token)

    assert_unauthenticated_for_sessions(response)


# --- AUTH-04 on every protected endpoint (M7) --------------------------------


@pytest.mark.parametrize(
    ("method", "concrete_path", "contract_path"),
    [
        ("post", "/me/loans", "/me/loans"),
        ("post", "/me/loans/1/return", "/me/loans/{loan_id}/return"),
        ("post", "/me/sessions", "/me/sessions"),
        ("get", "/me/status", "/me/status"),
        ("patch", "/readers/1/level", "/readers/{reader_id}/level"),
        ("post", "/items", "/items"),
        ("get", "/items", "/items"),
        ("delete", "/items/1", "/items/{item_id}"),
    ],
)
def test_every_protected_endpoint_rejects_a_missing_token(client, db, method, concrete_path, contract_path):
    response = client.request(method, concrete_path, json={} if method in ("post", "patch") else None)

    assert response.status_code == 401
    validate(response.json(), schema_for(contract_path, method, 401))


def test_token_lifetime_defaults_to_sixty_minutes(client, db):
    token = login(client, make_reader(db))

    stored = db.query(Token).filter_by(token=token).one()

    assert DEFAULT_TOKEN_LIFETIME_MINUTES == 60
    remaining = stored.expires_at - real_now()
    assert abs(remaining - timedelta(minutes=DEFAULT_TOKEN_LIFETIME_MINUTES)) <= timedelta(seconds=5)


def test_token_lifetime_follows_the_configured_setting(client, db, monkeypatch):
    monkeypatch.setenv("TOKEN_LIFETIME_MINUTES", "5")
    token = login(client, make_reader(db))

    stored = db.query(Token).filter_by(token=token).one()

    remaining = stored.expires_at - real_now()
    assert abs(remaining - timedelta(minutes=5)) <= timedelta(seconds=5)


def test_token_lifetime_ignores_the_reader_s_own_clock(client, db):
    reader_far_in_the_past = make_reader(db, clock_time=real_now() - timedelta(days=365))

    token = login(client, reader_far_in_the_past)

    stored = db.query(Token).filter_by(token=token).one()
    remaining = stored.expires_at - real_now()  # measured against real time, not the reader's clock
    assert abs(remaining - timedelta(minutes=DEFAULT_TOKEN_LIFETIME_MINUTES)) <= timedelta(seconds=5)


# --- CLK-07: fractions of a second are never significant (M1) ---------------


