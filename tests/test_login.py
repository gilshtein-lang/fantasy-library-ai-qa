from pathlib import Path

import yaml
from jsonschema import validate
from openapi_spec_validator import validate as validate_openapi

from app.models import Token, User
from app.security import hash_password

CONTRACT = yaml.safe_load((Path(__file__).parent.parent / "openapi.yaml").read_text())
LOGIN_RESPONSES = CONTRACT["paths"]["/auth/login"]["post"]["responses"]


def schema_of(status_code: int) -> dict:
    return LOGIN_RESPONSES[str(status_code)]["content"]["application/json"]["schema"]


def make_user(db, login: str, password: str, role: str = "reader", level: str | None = "mage") -> User:
    user = User(login=login, password_hash=hash_password(password), role=role, level=level, clock_time=None)
    db.add(user)
    db.commit()
    return user


def test_contract_is_valid_openapi():
    validate_openapi(CONTRACT)


def test_login_with_valid_credentials_returns_a_token(client, db):  # AUTH-02
    make_user(db, "reader-a", "correct horse battery staple")

    response = client.post("/auth/login", json={"login": "reader-a", "password": "correct horse battery staple"})

    assert response.status_code == 200
    body = response.json()
    validate(body, schema_of(200))
    assert body["token"]
    stored = db.query(Token).filter_by(token=body["token"]).one()
    assert stored.user_id == db.query(User).filter_by(login="reader-a").one().id


def test_login_with_wrong_password_is_rejected(client, db):  # AUTH-03
    make_user(db, "reader-b", "the-real-password")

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
    make_user(db, "reader-c", "a-password")

    first = client.post("/auth/login", json={"login": "reader-c", "password": "a-password"})
    second = client.post("/auth/login", json={"login": "reader-c", "password": "a-password"})

    assert first.json()["token"] != second.json()["token"]
    assert db.query(Token).count() == 2
