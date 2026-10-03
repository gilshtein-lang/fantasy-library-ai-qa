"""Test mode (CLK-02, CLK-03, CLK-04, CC-49, CC-50; DEC-65)."""

import pytest

from app.clock import TEST_MODE_ON_VALUE, is_test_mode
from app.models import GrimoireSession, Loan, User

from .conftest import (
    CONTRACT,
    DEFAULT_PASSWORD,
    OUTSIDE_HALL_HOURS,
    WITHIN_HALL_HOURS,
    assert_validation_error,
    borrow,
    login,
    make_book,
    make_grimoire,
    make_librarian,
    make_reader,
    start_session,
    use_test_mode,
)

NOT_THE_ON_VALUE = [None, "", "0", "false", "true", "yes", "on", "off", f" {TEST_MODE_ON_VALUE}", f"{TEST_MODE_ON_VALUE} ", "11"]

ACTIONS = [
    pytest.param(borrow, make_book, Loan, id="borrow"),
    pytest.param(start_session, make_grimoire, GrimoireSession, id="session"),
]


# --- 1. ENVIRONMENT VARIABLE evaluation --------------------------------------

@pytest.mark.parametrize("value, expected", [(TEST_MODE_ON_VALUE, True), *[(v, False) for v in NOT_THE_ON_VALUE]])
def test_test_mode_flag_evaluation(monkeypatch, value, expected):  # CLK-02, CLK-04
    use_test_mode(monkeypatch, value)
    assert is_test_mode() is expected


# --- 2. CLOCK IGNORE VS USE DEPENDING ON TEST MODE -----------------------------

@pytest.mark.parametrize("act, make_target, model", ACTIONS)
@pytest.mark.parametrize("mode, expected_status, expected_count", [
    *[(m, 409, 0) for m in NOT_THE_ON_VALUE],  # OFF: real time used (hall closed -> 409)
    (TEST_MODE_ON_VALUE, 201, 1),              # ON: stored reader time used -> 201
])
def test_stored_reader_clock_behavior_by_test_mode(
    client, db, monkeypatch, act, make_target, model, mode, expected_status, expected_count
):  # CLK-03, CLK-04, CC-49
    use_test_mode(monkeypatch, mode)
    monkeypatch.setattr("app.clock.real_now", lambda: OUTSIDE_HALL_HOURS)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    target = make_target(db)

    response = act(client, reader, target.id)

    assert response.status_code == expected_status
    assert db.query(model).count() == expected_count


# --- 3. CONTRACT & API SAFETY AGAINST CLOCK MANIPULATION ---------------------

def test_no_route_or_contract_field_lets_a_client_set_a_clock():  # CLK-04, CC-50
    def names(node):
        if isinstance(node, dict):
            for k, v in node.items():
                yield k
                yield from names(v)
        elif isinstance(node, list):
            for v in node:
                yield from names(v)

    for name in names(CONTRACT):
        assert "clock" not in str(name).lower(), name


# --- 4. REQUEST BODY & QUERY INJECTION PREVENTION -----------------------------

def test_a_clock_value_sent_in_a_request_is_refused_and_changes_no_clock(client, db):  # CLK-04, CC-50
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    librarian = make_librarian(db, clock_time=WITHIN_HALL_HOURS)
    book, grimoire = make_book(db), make_grimoire(db)

    reader_token, librarian_token = login(client, reader), login(client, librarian)
    injected = {"clock_time": "2020-01-01T00:00:00"}

    attempts = [
        ("post", "/auth/login", None, {"login": reader.login, "password": DEFAULT_PASSWORD}),
        ("post", "/me/loans", reader_token, {"item_id": book.id}),
        ("post", "/me/sessions", reader_token, {"item_id": grimoire.id}),
        ("post", "/items", librarian_token, {"title": "Any title", "kind": "book"}),
        ("patch", f"/readers/{reader.id}/level", librarian_token, {"level": "archmage"}),
    ]
    clocks_before = {user.id: user.clock_time for user in db.query(User).all()}

    for method, path, token, body in attempts:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        response = getattr(client, method)(path, json={**body, **injected}, headers=headers)
        route = path.replace(str(reader.id), "{reader_id}")
        assert_validation_error(response, route, method, field="clock_time")

    db.expire_all()
    assert {user.id: user.clock_time for user in db.query(User).all()} == clocks_before


@pytest.mark.parametrize("path, item_kind", [("/me/loans", "book"), ("/me/sessions", "grimoire")])
def test_a_clock_value_in_the_query_string_never_becomes_anyone_s_time(client, db, path, item_kind):  # CLK-04, CC-50
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    item = make_book(db) if item_kind == "book" else make_grimoire(db)

    response = client.post(
        path,
        params={"clock_time": "2020-01-01T00:00:00"},
        json={"item_id": item.id},
        headers={"Authorization": f"Bearer {login(client, reader)}"},
    )

    assert response.status_code == 201
    db.expire_all()
    assert db.get(User, reader.id).clock_time == WITHIN_HALL_HOURS
    started = response.json().get("borrowed_at") or response.json().get("started_at")
    assert started == WITHIN_HALL_HOURS.isoformat()