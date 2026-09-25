import itertools
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest
import yaml
from jsonschema import validate
from openapi_spec_validator import validate as validate_openapi

from app.models import GrimoireSession, Item, User
from app.rules.grimoire import LATEST_START, OPENING, SESSION_LENGTH
from app.security import hash_password

CONTRACT = yaml.safe_load((Path(__file__).parent.parent / "openapi.yaml").read_text())
RESPONSES = CONTRACT["paths"]["/me/sessions"]["post"]["responses"]

# One arbitrary calendar day is enough: no rule under test depends on which day it is.
TEST_DAY = date(2026, 9, 24)

_unique = itertools.count(1)


def schema_of(status_code: int) -> dict:
    return RESPONSES[str(status_code)]["content"]["application/json"]["schema"]


def at(hour: int, minute: int = 0, second: int = 0) -> datetime:
    """A moment on the fixed test day, so callers only ever state hall-local time."""
    return datetime.combine(TEST_DAY, time(hour, minute, second))


def iso(moment: datetime) -> str:
    return moment.isoformat()


def make_reader(db, level: str, now: datetime) -> User:
    login = f"reader-{next(_unique)}"
    password = "test-password"
    reader = User(login=login, password_hash=hash_password(password), role="reader", level=level, clock_time=now)
    db.add(reader)
    db.commit()
    reader.plain_password = password  # test-only convenience, not a mapped column
    return reader


def make_grimoire(db) -> Item:
    grimoire = Item(title=f"Grimoire {next(_unique)}", kind="grimoire", copies=1)
    db.add(grimoire)
    db.commit()
    return grimoire


def login(client, reader: User) -> str:
    response = client.post("/auth/login", json={"login": reader.login, "password": reader.plain_password})
    assert response.status_code == 200, response.json()
    return response.json()["token"]


def start_session(client, reader: User, item: Item):
    token = login(client, reader)
    return client.post(
        "/me/sessions",
        json={"item_id": item.id},
        headers={"Authorization": f"Bearer {token}"},
    )


def assert_rejected(response, status_code: int, expected_fragment: str, db, *, existing_sessions: int = 0) -> None:
    assert response.status_code == status_code
    body = response.json()
    validate(body, schema_of(status_code))
    assert expected_fragment in body["detail"]  # the message states the reason (LOAN-10)
    assert db.query(GrimoireSession).count() == existing_sessions  # the rejection created nothing


def assert_accepted(response, db, *, started_at: datetime) -> dict:
    assert response.status_code == 201
    body = response.json()
    validate(body, schema_of(201))
    assert body["started_at"] == iso(started_at)
    assert body["ends_at"] == iso(started_at + SESSION_LENGTH)
    return body


# --- Contract -----------------------------------------------------------------


def test_contract_is_valid_openapi():
    validate_openapi(CONTRACT)


# --- GRM-01: level ---------------------------------------------------------


def test_mage_starts_grimoire_session(client, db):
    now = at(OPENING.hour + 2)  # any moment inside the allowed window
    mage = make_reader(db, "mage", now)
    grimoire = make_grimoire(db)

    response = start_session(client, mage, grimoire)

    body = assert_accepted(response, db, started_at=now)
    stored = db.query(GrimoireSession).filter_by(id=body["session_id"]).one()
    assert stored.reader_id == mage.id
    assert stored.item_id == grimoire.id


def test_apprentice_cannot_start_grimoire_session(db, client):  # CC-01, GRM-01
    now = at(OPENING.hour + 2)
    apprentice = make_reader(db, "apprentice", now)
    grimoire = make_grimoire(db)

    response = start_session(client, apprentice, grimoire)

    assert_rejected(response, 403, "Mage", db)


def test_apprentice_rejected_even_when_grimoire_is_busy(client, db):
    """Rule order: level is checked before the hall-hours and busy checks."""
    now = at(OPENING.hour + 2)
    busy_until = now + timedelta(minutes=1)
    mage = make_reader(db, "mage", now)
    grimoire = make_grimoire(db)
    start_session(client, mage, grimoire)

    apprentice = make_reader(db, "apprentice", busy_until)
    response = start_session(client, apprentice, grimoire)

    assert response.status_code == 403  # not 409 (busy), even though the grimoire is busy


# --- GRM-03: the start window -----------------------------------------------


@pytest.mark.parametrize(
    "moment, rejection_fragment",
    [
        pytest.param(
            datetime.combine(TEST_DAY, OPENING) - timedelta(seconds=1),
            "closed",
            id="CC-06 one second before opening",
        ),
        pytest.param(datetime.combine(TEST_DAY, OPENING), None, id="CC-07 opening"),
        pytest.param(datetime.combine(TEST_DAY, LATEST_START), None, id="CC-08 latest start"),
        pytest.param(
            datetime.combine(TEST_DAY, LATEST_START) + timedelta(seconds=1),
            "interrupted",
            id="CC-09 one second after the latest start",
        ),
    ],
)
def test_session_start_window_boundaries(client, db, moment, rejection_fragment):  # GRM-03
    mage = make_reader(db, "mage", moment)
    grimoire = make_grimoire(db)

    response = start_session(client, mage, grimoire)

    if rejection_fragment is None:
        assert_accepted(response, db, started_at=moment)
    else:
        assert_rejected(response, 409, rejection_fragment, db)


def test_start_at_closing_time_is_rejected(client, db):  # CC-10
    closing = datetime.combine(TEST_DAY, LATEST_START) + SESSION_LENGTH
    mage = make_reader(db, "mage", closing)
    grimoire = make_grimoire(db)

    response = start_session(client, mage, grimoire)

    assert_rejected(response, 409, "interrupted", db)


def test_late_start_rejected_even_when_grimoire_is_free(client, db):
    """Rule order: hall hours are checked before the busy check."""
    closing = datetime.combine(TEST_DAY, LATEST_START) + SESSION_LENGTH
    mage = make_reader(db, "mage", closing)
    grimoire = make_grimoire(db)  # free: no prior session

    response = start_session(client, mage, grimoire)

    assert_rejected(response, 409, "interrupted", db)  # the hall-hours message, not a busy one


# --- GRM-04, GRM-05: one grimoire, one active session -----------------------


def test_grimoire_busy_and_free_boundaries(client, db):  # CC-11 to CC-13
    now = at(OPENING.hour + 2)
    grimoire = make_grimoire(db)
    first_reader = make_reader(db, "mage", now)
    first = start_session(client, first_reader, grimoire)
    busy_until = assert_accepted(first, db, started_at=now)["ends_at"]

    just_after_start = make_reader(db, "mage", now + timedelta(minutes=1))
    early = start_session(client, just_after_start, grimoire)
    assert_rejected(early, 409, busy_until, db, existing_sessions=1)  # CC-11: message states when free

    just_before_end = make_reader(db, "mage", datetime.fromisoformat(busy_until) - timedelta(seconds=1))
    late = start_session(client, just_before_end, grimoire)
    assert_rejected(late, 409, busy_until, db, existing_sessions=1)  # CC-12

    at_the_end = make_reader(db, "mage", datetime.fromisoformat(busy_until))
    freed = start_session(client, at_the_end, grimoire)
    assert_accepted(freed, db, started_at=datetime.fromisoformat(busy_until))  # CC-13


def test_grimoire_limit_is_per_grimoire(client, db):  # CC-14
    now = at(OPENING.hour + 2)
    first_grimoire = make_grimoire(db)
    second_grimoire = make_grimoire(db)
    first_reader = make_reader(db, "mage", now)
    start_session(client, first_reader, first_grimoire)

    second_reader = make_reader(db, "mage", now + timedelta(minutes=1))
    response = start_session(client, second_reader, second_grimoire)

    assert_accepted(response, db, started_at=now + timedelta(minutes=1))


def test_grimoire_free_exactly_at_latest_start(client, db):  # CC-15
    first_start = datetime.combine(TEST_DAY, LATEST_START) - SESSION_LENGTH
    grimoire = make_grimoire(db)
    first_reader = make_reader(db, "mage", first_start)
    first = start_session(client, first_reader, grimoire)
    busy_until = assert_accepted(first, db, started_at=first_start)["ends_at"]
    assert busy_until == iso(datetime.combine(TEST_DAY, LATEST_START))

    just_before_free = make_reader(db, "mage", datetime.fromisoformat(busy_until) - timedelta(seconds=1))
    still_busy = start_session(client, just_before_free, grimoire)
    assert_rejected(still_busy, 409, busy_until, db, existing_sessions=1)

    at_latest_start = make_reader(db, "mage", datetime.fromisoformat(busy_until))
    response = start_session(client, at_latest_start, grimoire)
    assert_accepted(response, db, started_at=datetime.fromisoformat(busy_until))


# --- GRM-02: no operation to end, pause or shorten a session ----------------


def test_no_endpoint_ends_pauses_or_shortens_a_session(client):  # CC-05
    from app.main import app

    suspect_words = ("end", "finish", "stop", "pause", "cancel", "shorten")
    session_paths = {
        path: methods
        for path, methods in app.openapi()["paths"].items()
        if "sessions" in path
    }

    assert session_paths, "expected at least the start-session path to exist"
    for path, methods in session_paths.items():
        assert set(methods) == {"post"} and path.rstrip("/").endswith("sessions"), (
            f"unexpected session route {set(methods)} {path}: "
            "a session must only be started, never ended, paused or shortened"
        )
        assert not any(word in path.lower() for word in suspect_words)


# --- GRM-06: at most one active session per reader --------------------------


def test_reader_cannot_start_a_second_active_session(client, db):  # GRM-06
    now = at(OPENING.hour + 2)
    mage = make_reader(db, "mage", now)
    first_grimoire = make_grimoire(db)
    second_grimoire = make_grimoire(db)
    first = start_session(client, mage, first_grimoire)
    busy_until = assert_accepted(first, db, started_at=now)["ends_at"]

    response = start_session(client, mage, second_grimoire)

    assert_rejected(response, 409, busy_until, db, existing_sessions=1)


def test_reader_can_start_a_new_session_after_the_previous_one_ended(client, db):  # GRM-06 boundary
    now = at(OPENING.hour + 2)
    mage = make_reader(db, "mage", now)
    first_grimoire = make_grimoire(db)
    second_grimoire = make_grimoire(db)
    first = start_session(client, mage, first_grimoire)
    busy_until = assert_accepted(first, db, started_at=now)["ends_at"]

    mage.clock_time = datetime.fromisoformat(busy_until)
    db.commit()
    response = start_session(client, mage, second_grimoire)

    assert_accepted(response, db, started_at=datetime.fromisoformat(busy_until))

