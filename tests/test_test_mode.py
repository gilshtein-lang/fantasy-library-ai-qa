"""Test mode (CLK-02, CLK-03, CLK-04, CC-49, CC-50; DEC-65).

A reader's stored clock is honoured only when the environment variable is exactly the "on"
value. In every other case, including when the variable is missing, the application uses the
real time and the stored value is ignored. The API has no way to set a clock in any mode.
"""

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

# A value that is not the "on" value in any spelling the code could plausibly accept by accident.
NOT_THE_ON_VALUE = ["", "0", "false", "true", "yes", "on", "off", f" {TEST_MODE_ON_VALUE}", f"{TEST_MODE_ON_VALUE} ", "11"]

ACTIONS = [
    pytest.param(borrow, make_book, Loan, id="borrow"),
    pytest.param(start_session, make_grimoire, GrimoireSession, id="session"),
]


def test_test_mode_is_off_when_the_variable_is_missing(monkeypatch):  # CLK-02
    use_test_mode(monkeypatch, None)

    assert is_test_mode() is False


@pytest.mark.parametrize("value", NOT_THE_ON_VALUE)
def test_any_value_other_than_the_exact_on_value_leaves_test_mode_off(monkeypatch, value):  # CLK-02, CLK-04
    use_test_mode(monkeypatch, value)

    assert is_test_mode() is False


def test_the_exact_on_value_turns_test_mode_on(monkeypatch):  # CLK-02
    use_test_mode(monkeypatch, TEST_MODE_ON_VALUE)

    assert is_test_mode() is True


@pytest.mark.parametrize("act, make_target, model", ACTIONS)
@pytest.mark.parametrize("mode", [None, *NOT_THE_ON_VALUE])
def test_with_test_mode_off_a_stored_reader_clock_is_ignored(
    client, db, monkeypatch, act, make_target, model, mode
):  # CLK-04, CC-49
    """The stored clock says 11:00 (hall open), the real time is 03:00 (hall closed).
    Only the real time may decide."""
    use_test_mode(monkeypatch, mode)
    monkeypatch.setattr("app.clock.real_now", lambda: OUTSIDE_HALL_HOURS)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    target = make_target(db)

    response = act(client, reader, target.id)

    assert response.status_code == 409  # the hall is closed at the real time
    assert db.query(model).count() == 0


@pytest.mark.parametrize("act, make_target, model", ACTIONS)
def test_with_test_mode_on_the_same_stored_clock_is_used(client, db, monkeypatch, act, make_target, model):  # CLK-03
    """The counterpart of the test above: the very same setup succeeds in test mode, so that
    test fails because of the mode and not because of some other reason."""
    use_test_mode(monkeypatch, TEST_MODE_ON_VALUE)
    monkeypatch.setattr("app.clock.real_now", lambda: OUTSIDE_HALL_HOURS)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    target = make_target(db)

    response = act(client, reader, target.id)

    assert response.status_code == 201
    assert db.query(model).count() == 1


def test_no_route_or_contract_field_lets_a_client_set_a_clock():  # CLK-04, CC-50
    def names(node):
        if isinstance(node, dict):
            for key, value in node.items():
                yield key
                yield from names(value)
        elif isinstance(node, list):
            for value in node:
                yield from names(value)

    for name in names(CONTRACT):
        assert "clock" not in str(name).lower(), name


def test_a_clock_value_sent_in_a_request_is_refused_and_changes_no_clock(client, db):  # CLK-04, CC-50
    """Worst case: test mode is on. A body naming a clock is refused with a 422 that points at
    that field, and nobody's stored clock moves. Login has no token, the others do."""
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    librarian = make_librarian(db, clock_time=WITHIN_HALL_HOURS)
    book = make_book(db)
    grimoire = make_grimoire(db)
    reader_token = login(client, reader)
    librarian_token = login(client, librarian)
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
    token = login(client, reader)

    response = client.post(
        path,
        params={"clock_time": "2020-01-01T00:00:00"},
        json={"item_id": item.id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 201
    db.expire_all()
    assert db.get(User, reader.id).clock_time == WITHIN_HALL_HOURS
    started = response.json().get("borrowed_at") or response.json().get("started_at")
    assert started == WITHIN_HALL_HOURS.isoformat()  # the reader's own stored clock, not the query value
