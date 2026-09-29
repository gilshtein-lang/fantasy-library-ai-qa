import statistics
import time

from jsonschema import validate

from app.models import Token

from .conftest import make_reader, schema_for


def schema_of(status_code: int) -> dict:
    return schema_for("/auth/login", "post", status_code)


# --- AUTH-03: login and wrong-password failures don't leak which is which -----


def test_unknown_login_and_wrong_password_take_about_the_same_time(client, db):
    """L7: verify_password must run for an unknown login too (against DUMMY_HASH),
    so a timing measurement can't be used to find out which logins exist."""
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

    # A tenfold difference is well beyond timing noise and would still be a clear signal
    # to an attacker; anything this close could not be used to tell the two cases apart.
    assert unknown_login > known_wrong_password / 10


def test_login_with_valid_credentials_returns_a_token(client, db):  # AUTH-02
    reader = make_reader(db, login="reader-a", password="correct horse battery staple")

    response = client.post("/auth/login", json={"login": "reader-a", "password": "correct horse battery staple"})

    assert response.status_code == 200
    body = response.json()
    validate(body, schema_of(200))
    assert body["token"]
    stored = db.query(Token).filter_by(token=body["token"]).one()
    assert stored.user_id == reader.id


def test_login_with_wrong_password_is_rejected(client, db):  # AUTH-03
    make_reader(db, login="reader-b", password="the-real-password")

    response = client.post("/auth/login", json={"login": "reader-b", "password": "not-the-password"})

    assert response.status_code == 401
    body = response.json()
    validate(body, schema_of(401))
    assert "detail" in body
    assert db.query(Token).count() == 0  # no token issued


def test_login_with_unknown_login_is_rejected(client, db):  # AUTH-03
    response = client.post("/auth/login", json={"login": "nobody", "password": "anything"})

    assert response.status_code == 401
    body = response.json()
    validate(body, schema_of(401))
    assert db.query(Token).count() == 0


def test_login_gives_a_different_token_each_time(client, db):
    make_reader(db, login="reader-c", password="a-password")

    first = client.post("/auth/login", json={"login": "reader-c", "password": "a-password"})
    second = client.post("/auth/login", json={"login": "reader-c", "password": "a-password"})

    assert first.json()["token"] != second.json()["token"]
    assert db.query(Token).count() == 2
