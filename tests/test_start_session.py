from datetime import datetime, timedelta

import pytest
from jsonschema import validate

from app.main import app
from app.models import GrimoireSession
from app.rules.grimoire import LATEST_START, OPENING, SESSION_LENGTH
from app.rules.loan import HALL_CLOSING

from .conftest import (
    NONEXISTENT_ITEM_ID,
    age_loan_past_due,
    at,
    borrow,
    iso,
    make_book,
    make_grimoire,
    make_reader,
    on_test_day,
    rejection_asserter,
    schema_getter,
    set_clock,
    start_session,
)

schema_of = schema_getter("/me/sessions", "post")
assert_rejected = rejection_asserter("/me/sessions", GrimoireSession)


def assert_accepted(response, db, *, started_at: datetime) -> dict:
    assert response.status_code == 201
    body = response.json()
    validate(body, schema_of(201))
    assert body["started_at"] == iso(started_at)
    assert body["ends_at"] == iso(started_at + SESSION_LENGTH)
    return body


# --- 1. ROLES, LEVELS & DEC-51 PRECEDENCE MATRIX ------------------------------

@pytest.mark.parametrize(
    "level, setup_case, expected_status, expected_fragment",
    [
        ("mage", "valid", 201, None),  # CC-02
        ("archmage", "valid", 201, None),  # CC-03
        ("apprentice", "valid", 403, "Mage"),  # CC-01, GRM-01
        ("apprentice", "grimoire_busy", 403, "Mage"),  # Level before busy
        ("apprentice", "outside_hours", 403, "Mage"),  # Level before hours
        ("apprentice", "nonexistent_item", 404, None),  # Item lookup before level
        ("apprentice", "overdue", 403, "Mage"),  # Level before overdue
    ],
)
def test_start_session_levels_and_precedence(
    client, db, level, setup_case, expected_status, expected_fragment
):  # GRM-01, GRM-05, GRM-07, DEC-51
    now = at(OPENING.hour + 2)
    reader = make_reader(db, level, now)
    existing_sessions = 0

    if setup_case == "grimoire_busy":
        mage = make_reader(db, "mage", now)
        grimoire = make_grimoire(db)
        start_session(client, mage, grimoire.id)
        target_item_id = grimoire.id
        existing_sessions = 1
    elif setup_case == "outside_hours":
        reader.clock_time = at(OPENING.hour - 1)
        db.commit()
        target_item_id = make_grimoire(db).id
    elif setup_case == "nonexistent_item":
        target_item_id = NONEXISTENT_ITEM_ID
    elif setup_case == "overdue":
        loan = borrow(client, reader, make_book(db).id).json()
        age_loan_past_due(db, loan["loan_id"], days_past_due=1)
        target_item_id = make_grimoire(db).id
    else:
        target_item_id = make_grimoire(db).id

    response = start_session(client, reader, target_item_id)

    if expected_status == 201:
        assert_accepted(response, db, started_at=now)
        stored = db.query(GrimoireSession).filter_by(reader_id=reader.id, item_id=target_item_id).one()
        assert stored.item_id == target_item_id
    elif expected_status == 404:
        assert response.status_code == 404
    else:
        assert_rejected(response, expected_status, db, expected_fragment, existing=existing_sessions)


# --- 2. HALL HOURS & START WINDOW BOUNDARIES ----------------------------------

@pytest.mark.parametrize(
    "moment, rejection_fragments",
    [
        pytest.param(on_test_day(OPENING) - timedelta(seconds=1), ("closed", OPENING.strftime("%H:%M")), id="CC-06 before opening"),
        pytest.param(on_test_day(OPENING), None, id="CC-07 opening"),
        pytest.param(on_test_day(LATEST_START), None, id="CC-08 latest start"),
        pytest.param(on_test_day(LATEST_START).replace(microsecond=900_000), None, id="CLK-07 microsecond before latest"),
        pytest.param(
            on_test_day(LATEST_START) + timedelta(seconds=1),
            ("interrupted", "shortened", HALL_CLOSING.strftime("%H:%M"), LATEST_START.strftime("%H:%M")),
            id="CC-09 after latest start",
        ),
        pytest.param(
            on_test_day(LATEST_START) + timedelta(seconds=1, microseconds=100_000),
            ("interrupted",),
            id="CLK-07 microsecond after latest",
        ),
        pytest.param(on_test_day(LATEST_START) + SESSION_LENGTH, ("interrupted",), id="CC-10 at closing"),
    ],
)
def test_session_start_window_boundaries(client, db, moment, rejection_fragments):  # GRM-03, CLK-07
    mage = make_reader(db, "mage", moment)
    grimoire = make_grimoire(db)

    response = start_session(client, mage, grimoire.id)

    if rejection_fragments is None:
        assert_accepted(response, db, started_at=moment if moment.microsecond == 0 else on_test_day(LATEST_START))
    else:
        assert_rejected(response, 409, db, rejection_fragments[0])
        detail = response.json()["detail"]
        for fragment in rejection_fragments:
            assert fragment in detail
        # the two reasons are told apart: a closed hall is not "too late", and the reverse
        assert ("interrupted" in detail) == ("interrupted" in rejection_fragments)


# --- 3. LATE START PRECEDENCE OVER BUSY CHECKS --------------------------------

@pytest.mark.parametrize("busy_type", ["free_grimoire", "busy_grimoire", "busy_reader"])
def test_late_start_precedence_over_busy_checks(client, db, busy_type):  # GRM-03 before GRM-05 and GRM-06
    latest = on_test_day(LATEST_START)
    too_late = latest + timedelta(minutes=30)
    first_start = latest - timedelta(hours=1)  # that session is still running after the latest start
    assert too_late < first_start + SESSION_LENGTH  # so the grimoire / the reader really is busy at `too_late`
    existing_sessions = 0
    busy_until = None

    if busy_type == "busy_grimoire":
        mage = make_reader(db, "mage", too_late)
        grimoire = make_grimoire(db)
        busy_until = assert_accepted(
            start_session(client, make_reader(db, "mage", first_start), grimoire.id), db, started_at=first_start
        )["ends_at"]
        existing_sessions = 1
    elif busy_type == "busy_reader":
        mage = make_reader(db, "mage", first_start)
        grimoire = make_grimoire(db)
        busy_until = assert_accepted(
            start_session(client, mage, make_grimoire(db).id), db, started_at=first_start
        )["ends_at"]
        set_clock(db, mage, too_late)
        existing_sessions = 1
    else:
        mage = make_reader(db, "mage", too_late)
        grimoire = make_grimoire(db)  # free: no prior session

    response = start_session(client, mage, grimoire.id)

    assert_rejected(response, 409, db, "interrupted", existing=existing_sessions)
    if busy_until is not None:
        assert busy_until not in response.json()["detail"]  # told about the hours, not about the busy session


# --- 4. GRIMOIRE BUSY / FREE BOUNDARIES --------------------------------------

def test_grimoire_busy_and_free_boundaries(client, db):  # GRM-04, GRM-05, CC-11 to CC-13
    now = at(OPENING.hour + 2)
    grimoire = make_grimoire(db)
    r1 = make_reader(db, "mage", now)
    busy_until = assert_accepted(start_session(client, r1, grimoire.id), db, started_at=now)["ends_at"]

    # Early attempt (CC-11)
    r2 = make_reader(db, "mage", now + timedelta(minutes=1))
    assert_rejected(start_session(client, r2, grimoire.id), 409, db, busy_until, existing=1)

    # 1s before end (CC-12)
    r3 = make_reader(db, "mage", datetime.fromisoformat(busy_until) - timedelta(seconds=1))
    assert_rejected(start_session(client, r3, grimoire.id), 409, db, busy_until, existing=1)

    # Exactly at end (CC-13)
    r4 = make_reader(db, "mage", datetime.fromisoformat(busy_until))
    assert_accepted(start_session(client, r4, grimoire.id), db, started_at=datetime.fromisoformat(busy_until))


def test_grimoire_free_exactly_at_latest_start(client, db):  # CC-15
    first_start = on_test_day(LATEST_START) - SESSION_LENGTH
    grimoire = make_grimoire(db)
    first = start_session(client, make_reader(db, "mage", first_start), grimoire.id)
    busy_until = assert_accepted(first, db, started_at=first_start)["ends_at"]
    assert busy_until == iso(on_test_day(LATEST_START))

    # 1s before free
    r_early = make_reader(db, "mage", datetime.fromisoformat(busy_until) - timedelta(seconds=1))
    assert_rejected(start_session(client, r_early, grimoire.id), 409, db, busy_until, existing=1)

    # At latest start
    r_exact = make_reader(db, "mage", datetime.fromisoformat(busy_until))
    assert_accepted(start_session(client, r_exact, grimoire.id), db, started_at=datetime.fromisoformat(busy_until))


# --- 5a. READER BUSY IS CHECKED BEFORE THE TARGET GRIMOIRE'S BUSY CHECK ------

def test_reader_busy_rejected_even_when_target_grimoire_is_also_busy(client, db):  # GRM-06 before GRM-05
    """The two busy-until times are made to differ on purpose, so the message in the response
    proves which check fired."""
    own_grimoire = make_grimoire(db)
    other_grimoire = make_grimoire(db)

    other_reader = make_reader(db, "mage", at(OPENING.hour))  # 10:00, ends 13:00
    other_busy_until = assert_accepted(
        start_session(client, other_reader, other_grimoire.id), db, started_at=at(OPENING.hour)
    )["ends_at"]

    mage = make_reader(db, "mage", at(OPENING.hour + 2))  # 12:00, ends 15:00
    own_busy_until = assert_accepted(
        start_session(client, mage, own_grimoire.id), db, started_at=at(OPENING.hour + 2)
    )["ends_at"]

    # At 12:30 both are true: the reader's own session and the other grimoire are busy.
    set_clock(db, mage, at(OPENING.hour + 2, 30))
    response = start_session(client, mage, other_grimoire.id)

    assert own_busy_until != other_busy_until  # otherwise the test wouldn't distinguish the order
    assert_rejected(response, 409, db, own_busy_until, existing=2)


# --- 5. READER BUSY & MULTI-GRIMOIRE LIMITS -----------------------------------

def test_reader_busy_and_multi_grimoire_limits(client, db):  # GRM-06, CC-14
    now = at(OPENING.hour)
    g1, g2, g3 = make_grimoire(db), make_grimoire(db), make_grimoire(db)
    m1, m2 = make_reader(db, "mage", now), make_reader(db, "mage", now + timedelta(minutes=1))

    # Single reader, multiple grimoires allowed for different readers (CC-14)
    start_session(client, m1, g1.id)
    assert_accepted(start_session(client, m2, g2.id), db, started_at=now + timedelta(minutes=1))

    # Same reader second active session rejected (GRM-06)
    busy_until = iso(now + SESSION_LENGTH)
    assert_rejected(start_session(client, m1, g3.id), 409, db, busy_until, existing=2)

    # New session allowed after previous ended (m1 is free at 13:00, g3 is completely free)
    m1.clock_time = datetime.fromisoformat(busy_until)
    db.commit()
    assert_accepted(start_session(client, m1, g3.id), db, started_at=datetime.fromisoformat(busy_until))


# --- 6. API CONTRACT RESTRICTION (GRM-02) ------------------------------------

def test_no_endpoint_ends_pauses_or_shortens_a_session():  # CC-05
    suspect_words = ("end", "finish", "stop", "pause", "cancel", "shorten")
    session_paths = {
        path: methods
        for path, methods in app.openapi()["paths"].items()
        if "sessions" in path
    }

    assert session_paths
    for path, methods in session_paths.items():
        assert set(methods) == {"post"} and path.rstrip("/").endswith("sessions")
        assert not any(word in path.lower() for word in suspect_words)