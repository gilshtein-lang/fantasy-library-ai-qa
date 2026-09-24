from datetime import datetime
from pathlib import Path

import yaml
from jsonschema import validate
from openapi_spec_validator import validate as validate_openapi

from app.models import GrimoireSession, Item, User

CONTRACT = yaml.safe_load((Path(__file__).parent.parent / "openapi.yaml").read_text())
RESPONSES = CONTRACT["paths"]["/me/sessions"]["post"]["responses"]


def schema_of(code: str) -> dict:
    return RESPONSES[code]["content"]["application/json"]["schema"]


def make_reader(db, login: str, level: str, now: datetime) -> User:
    reader = User(login=login, password_hash="x", role="reader", level=level, clock_time=now)
    db.add(reader)
    db.commit()
    return reader


def make_grimoire(db, title: str) -> Item:
    grimoire = Item(title=title, kind="grimoire", copies=1)
    db.add(grimoire)
    db.commit()
    return grimoire


def start_session(client, login: str, item_id: int):
    return client.post("/me/sessions", json={"item_id": item_id}, headers={"X-Reader-Login": login})


NOON = datetime(2026, 9, 24, 12, 0, 0)


def test_contract_is_valid_openapi():
    validate_openapi(CONTRACT)


def test_mage_starts_grimoire_session_at_noon(client, db):
    mage = make_reader(db, "mage-001", "mage", NOON)
    grimoire = make_grimoire(db, "Grimoire of Test 001")

    response = start_session(client, "mage-001", grimoire.id)

    assert response.status_code == 201
    body = response.json()
    validate(body, schema_of("201"))  # the response matches the contract
    assert body["item_id"] == grimoire.id
    assert body["started_at"] == "2026-09-24T12:00:00"
    assert body["ends_at"] == "2026-09-24T15:00:00"  # session length 3 h

    stored = db.query(GrimoireSession).filter_by(id=body["session_id"]).one()
    assert stored.reader_id == mage.id


def test_apprentice_cannot_start_grimoire_session(client, db):  # CC-01, GRM-01
    make_reader(db, "apprentice-001", "apprentice", NOON)
    grimoire = make_grimoire(db, "Grimoire of Test 002")

    response = start_session(client, "apprentice-001", grimoire.id)

    assert response.status_code == 403
    body = response.json()
    validate(body, schema_of("403"))  # the rejection matches the contract
    assert "Mage" in body["detail"]  # the message states the reason (LOAN-10)
    assert db.query(GrimoireSession).count() == 0  # nothing was created
