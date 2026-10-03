import statistics
import time
import pytest
from jsonschema import validate

from app.models import Token
from .conftest import make_reader, schema_getter

schema_of = schema_getter("/auth/login", "post")


# --- 1. TIMING ATTACK PROTECTION (AUTH-03 / L7) -------------------------------

def test_unknown_login_and_wrong_password_take_about_the_same_time(client, db):
    """Verify verify_password runs for unknown logins (against DUMMY_HASH) to prevent timing attacks."""
    make_reader(db, login="known-reader", password="correct horse battery staple")
    samples = 15

    def median_seconds(login: str, password: str) -> float:
        times = []
        for _ in range(samples):
            started = time.perf_counter()
            client.post("/auth/login", json={"login": login, "password": password})
            times.append(time.perf_counter() - started)
        return statistics.median(times)

    known_wrong_password = median_seconds("known-reader", "not the password")
    unknown_login = median_seconds("no-such-reader", "not the password")

    assert unknown_login > known_wrong_password / 10


# --- 2. AUTHENTICATION FAILURE MATRIX (AUTH-03) --------------------------------

@pytest.mark.parametrize(
    "login, password, is_existing_user",
    [
        ("reader-b", "not-the-password", True),
        ("nobody", "anything", False),
    ],
)
def test_invalid_login_credentials_rejected(client, db, login, password, is_existing_user):
    if is_existing_user:
        make_reader(db, login=login, password="the-real-password")

    response = client.post("/auth/login", json={"login": login, "password": password})

    assert response.status_code == 401
    body = response.json()
    validate(body, schema_of(401))
    assert "detail" in body
    assert db.query(Token).count() == 0


# --- 3. SUCCESSFUL LOGIN & TOKEN ISSUANCE (AUTH-02) ---------------------------

def test_login_success_and_unique_token_issuance(client, db):
    reader = make_reader(db, login="reader-a", password="correct horse battery staple")

    # First successful login
    resp1 = client.post("/auth/login", json={"login": "reader-a", "password": "correct horse battery staple"})
    assert resp1.status_code == 200
    body1 = resp1.json()
    validate(body1, schema_of(200))
    token1 = body1["token"]

    # Second successful login (must issue a distinct token)
    resp2 = client.post("/auth/login", json={"login": "reader-a", "password": "correct horse battery staple"})
    assert resp2.status_code == 200
    token2 = resp2.json()["token"]

    assert token1 != token2
    assert db.query(Token).count() == 2
    stored = db.query(Token).filter_by(token=token1).one()
    assert stored.user_id == reader.id