from datetime import datetime

import pytest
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


def at(hour: int, minute: int, second: int) -> datetime:
    return datetime(2026, 9, 24, hour, minute, second)


@pytest.mark.parametrize(
    "now, status, expected",
    [
        pytest.param(at(9, 59, 59), 409, "closed", id="CC-06 09:59:59 hall closed"),
        pytest.param(at(10, 0, 0), 201, "2026-09-24T13:00:00", id="CC-07 10:00:00 accepted"),
        pytest.param(at(17, 0, 0), 201, "2026-09-24T20:00:00", id="CC-08 17:00:00 accepted"),
        pytest.param(at(17, 0, 1), 409, "interrupted", id="CC-09 17:00:01 too late"),
        pytest.param(at(20, 0, 0), 409, "interrupted", id="CC-10 20:00:00 too late"),
    ],
)
def test_session_start_window_boundaries(client, db, now, status, expected):  # GRM-03
    make_reader(db, "mage-002", "mage", now)
    grimoire = make_grimoire(db, "Grimoire of Test 003")

    response = start_session(client, "mage-002", grimoire.id)

    assert response.status_code == status
    body = response.json()
    validate(body, schema_of(str(status)))
    if status == 201:
        assert body["ends_at"] == expected  # session ends after exactly 3 hours
    else:
        assert expected in body["detail"]  # the message states the reason (LOAN-10)
        assert db.query(GrimoireSession).count() == 0


def test_grimoire_busy_and_free_boundaries(client, db):  # CC-11 to CC-13, GRM-04, GRM-05
    grimoire = make_grimoire(db, "Grimoire of Test 004")
    make_reader(db, "mage-a", "mage", at(12, 0, 0))
    first = start_session(client, "mage-a", grimoire.id)
    assert first.status_code == 201
    assert first.json()["ends_at"] == "2026-09-24T15:00:00"

    make_reader(db, "mage-b1", "mage", at(12, 1, 0))
    busy_early = start_session(client, "mage-b1", grimoire.id)
    assert busy_early.status_code == 409
    assert "15:00:00" in busy_early.json()["detail"]  # CC-11: message states when free
    assert db.query(GrimoireSession).count() == 1

    make_reader(db, "mage-b2", "mage", at(14, 59, 59))
    busy_late = start_session(client, "mage-b2", grimoire.id)
    assert busy_late.status_code == 409
    assert "15:00:00" in busy_late.json()["detail"]  # CC-12
    assert db.query(GrimoireSession).count() == 1

    make_reader(db, "mage-b3", "mage", at(15, 0, 0))
    free = start_session(client, "mage-b3", grimoire.id)
    assert free.status_code == 201  # CC-13: free from the exact end moment
    assert db.query(GrimoireSession).count() == 2


def test_grimoire_limit_is_per_grimoire(client, db):  # CC-14, GRM-04
    g1 = make_grimoire(db, "Grimoire of Test 005 G1")
    g2 = make_grimoire(db, "Grimoire of Test 005 G2")
    make_reader(db, "mage-c1", "mage", at(12, 0, 0))
    start_session(client, "mage-c1", g1.id)

    make_reader(db, "mage-c2", "mage", at(12, 1, 0))
    response = start_session(client, "mage-c2", g2.id)

    assert response.status_code == 201  # a different grimoire is unaffected


def test_grimoire_free_exactly_at_latest_start(client, db):  # CC-15, GRM-03 + GRM-05
    grimoire = make_grimoire(db, "Grimoire of Test 006")
    make_reader(db, "mage-d1", "mage", at(14, 0, 0))
    first = start_session(client, "mage-d1", grimoire.id)
    assert first.json()["ends_at"] == "2026-09-24T17:00:00"

    make_reader(db, "mage-d2", "mage", at(16, 59, 59))
    still_busy = start_session(client, "mage-d2", grimoire.id)
    assert still_busy.status_code == 409
    assert "17:00:00" in still_busy.json()["detail"]

    make_reader(db, "mage-d3", "mage", at(17, 0, 0))
    at_latest_start = start_session(client, "mage-d3", grimoire.id)
    assert at_latest_start.status_code == 201  # free at 17:00:00 and still a valid start


def test_apprentice_rejected_even_when_grimoire_is_busy(client, db):  # rule order: level before hours/busy
    grimoire = make_grimoire(db, "Grimoire of Test 007")
    make_reader(db, "mage-e", "mage", at(12, 0, 0))
    start_session(client, "mage-e", grimoire.id)

    make_reader(db, "apprentice-002", "apprentice", at(12, 1, 0))
    response = start_session(client, "apprentice-002", grimoire.id)

    assert response.status_code == 403  # level checked first, not busy (409)


def test_late_start_rejected_even_when_grimoire_is_free(client, db):  # rule order: hours before busy
    grimoire = make_grimoire(db, "Grimoire of Test 008")
    make_reader(db, "mage-f", "mage", at(20, 0, 0))
    response = start_session(client, "mage-f", grimoire.id)

    assert response.status_code == 409
    assert "interrupted" in response.json()["detail"]  # the hall-hours message, not a busy message

