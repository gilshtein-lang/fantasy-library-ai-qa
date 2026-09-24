from datetime import datetime
from pathlib import Path

import yaml
from jsonschema import validate
from openapi_spec_validator import validate as validate_openapi

from app.models import GrimoireSession, Item, User

CONTRACT = yaml.safe_load((Path(__file__).parent.parent / "openapi.yaml").read_text())
RESPONSE_201 = CONTRACT["paths"]["/me/sessions"]["post"]["responses"]["201"]["content"][
    "application/json"
]["schema"]


def test_mage_starts_grimoire_session_at_noon(client, db):
    validate_openapi(CONTRACT)  # the contract itself is valid OpenAPI

    mage = User(
        login="mage-001",
        password_hash="x",
        role="reader",
        level="mage",
        clock_time=datetime(2026, 9, 24, 12, 0, 0),
    )
    grimoire = Item(title="Grimoire of Test 001", kind="grimoire", copies=1)
    db.add_all([mage, grimoire])
    db.commit()

    response = client.post(
        "/me/sessions",
        json={"item_id": grimoire.id},
        headers={"X-Reader-Login": "mage-001"},
    )

    assert response.status_code == 201
    body = response.json()
    validate(body, RESPONSE_201)  # the response matches the contract
    assert body["item_id"] == grimoire.id
    assert body["started_at"] == "2026-09-24T12:00:00"
    assert body["ends_at"] == "2026-09-24T15:00:00"  # session length 3 h

    stored = db.query(GrimoireSession).filter_by(id=body["session_id"]).one()
    assert stored.reader_id == mage.id
