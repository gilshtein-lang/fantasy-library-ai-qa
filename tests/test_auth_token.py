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

PROTECTED_ENDPOINTS = [
    ("post", "/me/loans", "/me/loans"),
    ("post", "/me/loans/1/return", "/me/loans/{loan_id}/return"),
    ("post", "/me/sessions", "/me/sessions"),
    ("get", "/me/status", "/me/status"),
    ("patch", "/readers/1/level", "/readers/{reader_id}/level"),
    ("post", "/items", "/items"),
    ("get", "/items", "/items"),
    ("delete", "/items/1", "/items/{item_id}"),
    ("post", "/auth/logout", "/auth/logout"),
]

BAD_CREDENTIALS = {
    "missing": {},
    "no-bearer-scheme": {"Authorization": "just-a-token-no-bearer-scheme"},
    "unknown-token": {"Authorization": "Bearer this-token-was-never-issued"},
}


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def post_session(client, token: str):
    return client.post("/me/sessions", json={"item_id": NONEXISTENT_ITEM_ID}, headers=bearer(token))


@pytest.mark.parametrize("headers", BAD_CREDENTIALS.values(), ids=BAD_CREDENTIALS.keys())
@pytest.mark.parametrize(("method", "path", "contract_path"), PROTECTED_ENDPOINTS)
def test_every_protected_endpoint_rejects_missing_malformed_or_unknown_token(
    client, db, method, path, contract_path, headers
):  # AUTH-04
    response = client.request(method, path, json={} if method in ("post", "patch") else None, headers=headers)

    assert response.status_code == 401
    validate(response.json(), schema_for(contract_path, method, 401))


def test_token_is_dead_after_logout_and_cannot_log_out_twice(client, db):  # AUTH-07
    token = login(client, make_reader(db))

    first = client.post("/auth/logout", headers=bearer(token))
    second = client.post("/auth/logout", headers=bearer(token))

    assert first.status_code == 204
    assert db.query(Token).filter_by(token=token).count() == 0  # row is gone, not just marked
    assert second.status_code == 401
    validate(second.json(), schema_for("/auth/logout", "post", 401))
    assert_error_response(post_session(client, token), 401, "/me/sessions", "post")


@pytest.mark.parametrize(
    ("offset_seconds", "zone", "rejected"),
    [
        (-1, None, True),  # expired a second ago
        (30, None, False),  # wide margin on purpose: AUTH-08 needs no second-level precision
        (-1, FAR_EAST_ZONE, True),  # expiry is judged in library time (CLK-05)
    ],
    ids=["expired", "still-valid", "expired-in-library-zone"],
)
def test_token_expiry_boundary(client, db, monkeypatch, offset_seconds, zone, rejected):  # AUTH-08, CLK-01, CLK-05
    if zone:
        use_time_zone(monkeypatch, zone)
    token = login(client, make_reader(db))
    db.query(Token).filter_by(token=token).one().expires_at = real_now() + timedelta(seconds=offset_seconds)
    db.commit()

    response = post_session(client, token)

    if rejected:
        assert_error_response(response, 401, "/me/sessions", "post")
    else:
        assert response.status_code != 401  # auth passes; later rules (404: no such item) are unrelated


@pytest.mark.parametrize(
    ("env_minutes", "zone", "reader_clock_in_past"),
    [
        (None, None, False),  # default
        ("5", None, False),  # configured
        (None, FAR_EAST_ZONE, False),  # counted in library time zone
        (None, None, True),  # ignores the reader's own clock
    ],
    ids=["default", "configured", "library-zone", "ignores-reader-clock"],
)
def test_token_lifetime(client, db, monkeypatch, env_minutes, zone, reader_clock_in_past):  # AUTH-08, CLK-01, CLK-05
    assert DEFAULT_TOKEN_LIFETIME_MINUTES == 60
    if env_minutes:
        monkeypatch.setenv("TOKEN_LIFETIME_MINUTES", env_minutes)
    if zone:
        use_time_zone(monkeypatch, zone)
    reader = make_reader(db, clock_time=real_now() - timedelta(days=365) if reader_clock_in_past else None)

    token = login(client, reader)

    remaining = db.query(Token).filter_by(token=token).one().expires_at - real_now()
    expected = timedelta(minutes=int(env_minutes or DEFAULT_TOKEN_LIFETIME_MINUTES))
    assert abs(remaining - expected) <= timedelta(seconds=5)
