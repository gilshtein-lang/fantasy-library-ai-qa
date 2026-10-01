from datetime import datetime, timedelta

import pytest
from jsonschema import validate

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


# --- GRM-01: level ---------------------------------------------------------


def test_mage_starts_grimoire_session(client, db):  # CC-02
    now = at(OPENING.hour + 2)  # any moment inside the allowed window
    mage = make_reader(db, "mage", now)
    grimoire = make_grimoire(db)

    response = start_session(client, mage, grimoire.id)

    body = assert_accepted(response, db, started_at=now)
    stored = db.query(GrimoireSession).filter_by(id=body["session_id"]).one()
    assert stored.reader_id == mage.id
    assert stored.item_id == grimoire.id


def test_archmage_starts_grimoire_session(client, db):  # CC-03
    now = at(OPENING.hour + 2)
    archmage = make_reader(db, "archmage", now)
    grimoire = make_grimoire(db)

    response = start_session(client, archmage, grimoire.id)

    assert_accepted(response, db, started_at=now)


def test_apprentice_cannot_start_grimoire_session(db, client):  # CC-01, GRM-01
    now = at(OPENING.hour + 2)
    apprentice = make_reader(db, "apprentice", now)
    grimoire = make_grimoire(db)

    response = start_session(client, apprentice, grimoire.id)

    assert_rejected(response, 403, db, "Mage")


def test_apprentice_rejected_even_when_grimoire_is_busy(client, db):
    """Rule order: level is checked before the hall-hours and busy checks."""
    now = at(OPENING.hour + 2)
    busy_until = now + timedelta(minutes=1)
    mage = make_reader(db, "mage", now)
    grimoire = make_grimoire(db)
    start_session(client, mage, grimoire.id)

    apprentice = make_reader(db, "apprentice", busy_until)
    response = start_session(client, apprentice, grimoire.id)

    assert response.status_code == 403  # not 409 (busy), even though the grimoire is busy


def test_apprentice_rejected_even_outside_hall_hours(client, db):  # DEC-51: level before hours
    outside_hours = at(OPENING.hour - 1)  # would be 409 (closed) for anyone allowed to try
    apprentice = make_reader(db, "apprentice", outside_hours)

    response = start_session(client, apprentice, make_grimoire(db).id)

    assert response.status_code == 403  # not 409 (closed)


def test_apprentice_rejected_even_for_a_nonexistent_item(client, db):  # DEC-51: item lookup before level
    apprentice = make_reader(db, "apprentice", at(OPENING.hour + 2))

    response = start_session(client, apprentice, NONEXISTENT_ITEM_ID)

    assert response.status_code == 404  # not 403 (level): the item is checked first


def test_apprentice_rejected_even_when_also_overdue(client, db):  # DEC-51: GRM-01 before GRM-07/OVD-05
    now = at(OPENING.hour + 2)
    overdue_apprentice = make_reader(db, "apprentice", now)
    loan = borrow(client, overdue_apprentice, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=1)

    response = start_session(client, overdue_apprentice, make_grimoire(db).id)

    assert response.status_code == 403
    assert "Mage" in response.json()["detail"]  # told about the level, not the overdue block


# --- GRM-03: the start window -----------------------------------------------


@pytest.mark.parametrize(
    "moment, rejection_fragments",
    [
        pytest.param(
            on_test_day(OPENING) - timedelta(seconds=1),
            ("closed", OPENING.strftime("%H:%M")),  # CC-06: the hall is closed, and when it opens
            id="CC-06 one second before opening",
        ),
        pytest.param(on_test_day(OPENING), None, id="CC-07 opening"),
        pytest.param(on_test_day(LATEST_START), None, id="CC-08 latest start"),
        pytest.param(
            on_test_day(LATEST_START) + timedelta(seconds=1),
            ("interrupted", "shortened", HALL_CLOSING.strftime("%H:%M"), LATEST_START.strftime("%H:%M")),
            # CC-09: a session cannot be interrupted or shortened; the message names closing and latest start
            id="CC-09 one second after the latest start",
        ),
    ],
)
def test_session_start_window_boundaries(client, db, moment, rejection_fragments):  # GRM-03
    mage = make_reader(db, "mage", moment)
    grimoire = make_grimoire(db)

    response = start_session(client, mage, grimoire.id)

    if rejection_fragments is None:
        assert_accepted(response, db, started_at=moment)
    else:
        assert_rejected(response, 409, db, rejection_fragments[0])
        detail = response.json()["detail"]
        for fragment in rejection_fragments:
            assert fragment in detail
        # the two reasons are told apart: a closed hall is not "too late", and the reverse
        assert ("interrupted" in detail) == ("interrupted" in rejection_fragments)


def test_fractions_of_a_second_never_matter_at_the_latest_start_boundary(client, db):  # CLK-07
    on_the_boundary = on_test_day(LATEST_START).replace(microsecond=900_000)
    a_second_later = on_test_day(LATEST_START) + timedelta(seconds=1, microseconds=100_000)

    accepted = start_session(client, make_reader(db, "mage", on_the_boundary), make_grimoire(db).id)
    assert_accepted(accepted, db, started_at=on_test_day(LATEST_START))

    rejected = start_session(client, make_reader(db, "mage", a_second_later), make_grimoire(db).id)
    assert_rejected(rejected, 409, db, "interrupted", existing=1)


def test_start_at_closing_time_is_rejected(client, db):  # CC-10
    closing = on_test_day(LATEST_START) + SESSION_LENGTH
    mage = make_reader(db, "mage", closing)
    grimoire = make_grimoire(db)

    response = start_session(client, mage, grimoire.id)

    assert_rejected(response, 409, db, "interrupted")


def test_late_start_rejected_even_when_grimoire_is_free(client, db):
    """Rule order: hall hours are checked before the busy check."""
    closing = on_test_day(LATEST_START) + SESSION_LENGTH
    mage = make_reader(db, "mage", closing)
    grimoire = make_grimoire(db)  # free: no prior session

    response = start_session(client, mage, grimoire.id)

    assert_rejected(response, 409, db, "interrupted")  # the hall-hours message, not a busy one


def test_late_start_rejected_even_when_the_grimoire_is_also_busy(client, db):  # GRM-03 before GRM-05
    latest = on_test_day(LATEST_START)
    grimoire = make_grimoire(db)
    first_start = latest - timedelta(hours=1)  # its session is still running after the latest start
    busy_until = assert_accepted(
        start_session(client, make_reader(db, "mage", first_start), grimoire.id), db, started_at=first_start
    )["ends_at"]
    too_late = latest + timedelta(minutes=30)
    assert too_late < first_start + SESSION_LENGTH  # the grimoire really is busy at that moment

    response = start_session(client, make_reader(db, "mage", too_late), grimoire.id)  # late and busy

    assert_rejected(response, 409, db, "interrupted", existing=1)
    assert busy_until not in response.json()["detail"]  # told about the hours, not about the busy grimoire


# --- GRM-04, GRM-05: one grimoire, one active session -----------------------


def test_grimoire_busy_and_free_boundaries(client, db):  # CC-11 to CC-13
    now = at(OPENING.hour + 2)
    grimoire = make_grimoire(db)
    first_reader = make_reader(db, "mage", now)
    first = start_session(client, first_reader, grimoire.id)
    busy_until = assert_accepted(first, db, started_at=now)["ends_at"]

    just_after_start = make_reader(db, "mage", now + timedelta(minutes=1))
    early = start_session(client, just_after_start, grimoire.id)
    assert_rejected(early, 409, db, busy_until, existing=1)  # CC-11: message states when free

    just_before_end = make_reader(db, "mage", datetime.fromisoformat(busy_until) - timedelta(seconds=1))
    late = start_session(client, just_before_end, grimoire.id)
    assert_rejected(late, 409, db, busy_until, existing=1)  # CC-12

    at_the_end = make_reader(db, "mage", datetime.fromisoformat(busy_until))
    freed = start_session(client, at_the_end, grimoire.id)
    assert_accepted(freed, db, started_at=datetime.fromisoformat(busy_until))  # CC-13


def test_grimoire_limit_is_per_grimoire(client, db):  # CC-14
    now = at(OPENING.hour + 2)
    first_grimoire = make_grimoire(db)
    second_grimoire = make_grimoire(db)
    first_reader = make_reader(db, "mage", now)
    start_session(client, first_reader, first_grimoire.id)

    second_reader = make_reader(db, "mage", now + timedelta(minutes=1))
    response = start_session(client, second_reader, second_grimoire.id)

    assert_accepted(response, db, started_at=now + timedelta(minutes=1))


def test_grimoire_free_exactly_at_latest_start(client, db):  # CC-15
    first_start = on_test_day(LATEST_START) - SESSION_LENGTH
    grimoire = make_grimoire(db)
    first_reader = make_reader(db, "mage", first_start)
    first = start_session(client, first_reader, grimoire.id)
    busy_until = assert_accepted(first, db, started_at=first_start)["ends_at"]
    assert busy_until == iso(on_test_day(LATEST_START))

    just_before_free = make_reader(db, "mage", datetime.fromisoformat(busy_until) - timedelta(seconds=1))
    still_busy = start_session(client, just_before_free, grimoire.id)
    assert_rejected(still_busy, 409, db, busy_until, existing=1)

    at_latest_start = make_reader(db, "mage", datetime.fromisoformat(busy_until))
    response = start_session(client, at_latest_start, grimoire.id)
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
    first = start_session(client, mage, first_grimoire.id)
    busy_until = assert_accepted(first, db, started_at=now)["ends_at"]

    response = start_session(client, mage, second_grimoire.id)

    assert_rejected(response, 409, db, busy_until, existing=1)


def test_reader_busy_rejected_even_when_target_grimoire_is_also_busy(client, db):
    """Rule order: the reader's own busy-session check (GRM-06) is checked before
    the target grimoire's busy check (GRM-05). The two busy-until times are made to
    differ on purpose, so the message in the response proves which check fired."""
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
    mage.clock_time = at(OPENING.hour + 2, 30)
    db.commit()
    response = start_session(client, mage, other_grimoire.id)

    assert own_busy_until != other_busy_until  # otherwise the test wouldn't distinguish the order
    assert_rejected(response, 409, db, own_busy_until, existing=2)


def test_late_start_rejected_even_when_the_reader_is_also_busy(client, db):  # GRM-03 before GRM-06
    latest = on_test_day(LATEST_START)
    first_start = latest - timedelta(hours=1)  # the reader's session is still running after the latest start
    mage = make_reader(db, "mage", first_start)
    busy_until = assert_accepted(start_session(client, mage, make_grimoire(db).id), db, started_at=first_start)[
        "ends_at"
    ]
    too_late = latest + timedelta(minutes=30)
    assert too_late < first_start + SESSION_LENGTH  # the reader really is busy at that moment
    set_clock(db, mage, too_late)

    response = start_session(client, mage, make_grimoire(db).id)  # late and the reader is busy

    assert_rejected(response, 409, db, "interrupted", existing=1)
    assert busy_until not in response.json()["detail"]  # told about the hours, not about the busy reader


def test_reader_can_start_a_new_session_after_the_previous_one_ended(client, db):  # GRM-06 boundary
    now = at(OPENING.hour + 2)
    mage = make_reader(db, "mage", now)
    first_grimoire = make_grimoire(db)
    second_grimoire = make_grimoire(db)
    first = start_session(client, mage, first_grimoire.id)
    busy_until = assert_accepted(first, db, started_at=now)["ends_at"]

    mage.clock_time = datetime.fromisoformat(busy_until)
    db.commit()
    response = start_session(client, mage, second_grimoire.id)

    assert_accepted(response, db, started_at=datetime.fromisoformat(busy_until))
