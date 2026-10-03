from datetime import datetime, timedelta

import pytest
from jsonschema import validate

from app.models import Item

from .conftest import (
    NONEXISTENT_ITEM_ID,
    WITHIN_HALL_HOURS,
    add_item,
    age_loan_past_due,
    assert_error_response,
    borrow,
    list_items,
    login,
    make_book,
    make_grimoire,
    make_librarian,
    make_reader,
    my_status,
    remove_item,
    return_loan,
    schema_for,
    start_session,
)

ITEMS_PATH = "/items"
ITEM_PATH = "/items/{item_id}"
STATUS_PATH = "/me/status"


def item_count(db, item_id: int) -> int:
    return db.query(Item).filter_by(id=item_id).count()


# --- Happy paths: add, view -----------------------------------------------------


@pytest.mark.parametrize(("kind", "expected_copies"), [("book", 2), ("grimoire", 1)])  # CAT-05: literals check the spec
def test_librarian_adds_an_item(client, db, kind, expected_copies):  # CAT-01, CAT-03
    response = add_item(client, make_librarian(db), f"Test {kind}", kind)

    assert response.status_code == 201
    validate(response.json(), schema_for(ITEMS_PATH, "post", 201))
    assert response.json()["kind"] == kind
    assert response.json()["copies"] == expected_copies


@pytest.mark.parametrize(
    ("make_viewer", "kinds"),
    [
        pytest.param(make_reader, ("book", "grimoire"), id="reader"),
        pytest.param(make_librarian, ("book", "grimoire"), id="librarian"),
        pytest.param(make_reader, (), id="empty-catalog"),
    ],
)
def test_any_authenticated_user_sees_the_catalog(client, db, make_viewer, kinds):  # CAT-02
    librarian = make_librarian(db)
    added = [add_item(client, librarian, f"A {kind}", kind).json() for kind in kinds]

    response = list_items(client, make_viewer(db))

    assert response.status_code == 200
    validate(response.json(), schema_for(ITEMS_PATH, "get", 200))
    assert response.json() == added  # same items, same fields, in insertion order


# --- Removal: every outcome in one table (CAT-04) ---------------------------------


def _free_book(client, db, librarian):
    return make_book(db)


def _missing_item(client, db, librarian):
    return None


def _loaned_book(client, db, librarian):  # books have 2 copies: one on loan is enough to block
    book = make_book(db)
    assert borrow(client, make_reader(db, "mage", WITHIN_HALL_HOURS), book.id).status_code == 201
    return book


def _returned_book(client, db, librarian):
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = make_book(db)
    loan = borrow(client, reader, book.id).json()
    assert remove_item(client, librarian, book.id).status_code == 409  # blocked while the loan is open
    assert return_loan(client, reader, loan["loan_id"]).status_code == 200
    return book


def _grimoire_session(seconds_before_end: int):
    def setup(client, db, librarian):
        grimoire = make_grimoire(db)
        session = start_session(client, make_reader(db, "mage", WITHIN_HALL_HOURS), grimoire.id).json()
        # The librarian's Now is now_for(librarian); pinning it makes the boundary exact (as GRM-05).
        librarian.clock_time = datetime.fromisoformat(session["ends_at"]) - timedelta(seconds=seconds_before_end)
        db.commit()
        return grimoire

    return setup


@pytest.mark.parametrize(
    ("setup", "status", "fragment"),
    [
        pytest.param(_free_book, 200, None, id="free-item"),
        pytest.param(_returned_book, 200, None, id="loan-returned"),
        pytest.param(_grimoire_session(0), 200, None, id="session-just-ended"),
        pytest.param(_missing_item, 404, "Item", id="nonexistent"),
        pytest.param(_loaned_book, 409, "on loan", id="on-loan"),
        pytest.param(_grimoire_session(1), 409, "active session", id="session-1s-before-end"),
    ],
)
def test_removal_outcomes(client, db, setup, status, fragment):
    librarian = make_librarian(db)
    item = setup(client, db, librarian)
    item_id = item.id if item else NONEXISTENT_ITEM_ID
    snapshot = item and {"item_id": item.id, "title": item.title, "kind": item.kind}

    response = remove_item(client, librarian, item_id)

    if status == 200:
        assert response.status_code == 200
        validate(response.json(), schema_for(ITEM_PATH, "delete", 200))
        assert response.json() == snapshot
        assert item_count(db, item_id) == 0
        assert list_items(client, librarian).json() == []  # gone from the catalog view too
    else:
        assert_error_response(response, status, ITEM_PATH, "delete", expected_fragment=fragment)
        if item:
            assert item_count(db, item_id) == 1


# --- Role gates: role is checked before any lookup (CAT-03, CAT-04, CAT-06, AUTH-05, CC-42) ---


@pytest.mark.parametrize(
    ("method", "path", "make_actor", "body", "item_exists", "fragment"),
    [
        pytest.param("post", ITEMS_PATH, make_reader, {"title": "Forbidden Tome", "kind": "book"}, False, "librarian", id="reader-adds"),
        pytest.param("delete", ITEM_PATH, make_reader, None, True, "librarian", id="reader-removes-existing"),
        pytest.param("delete", ITEM_PATH, make_reader, None, False, "librarian", id="reader-removes-nonexistent"),
        pytest.param("get", STATUS_PATH, make_librarian, None, False, "readers", id="librarian-has-no-status"),
    ],
)
def test_wrong_role_is_rejected_with_403_and_changes_nothing(
    client, db, method, path, make_actor, body, item_exists, fragment
):
    item_id = make_book(db).id if item_exists else NONEXISTENT_ITEM_ID
    token = login(client, make_actor(db))

    response = client.request(
        method, path.format(item_id=item_id), json=body, headers={"Authorization": f"Bearer {token}"}
    )

    assert_error_response(response, 403, path, method, expected_fragment=fragment)
    assert db.query(Item).count() == int(item_exists)


# --- CAT-06: a reader's own status, every scenario in one table ---------------------
# Each scenario arranges the world and returns the expected values; the test compares exactly
# those keys. "overdue_flags" and "session_shown" are derived views of the response body.


def _status_nothing(client, db, reader):
    return {"blocked": False, "open_loans": [], "active_session": None}


def _status_open_loan(client, db, reader):
    book = make_book(db)
    loan = borrow(client, reader, book.id).json()
    return {
        "blocked": False,
        "open_loans": [{"loan_id": loan["loan_id"], "item_id": book.id, "due_at": loan["due_at"], "overdue": False}],
    }


def _status_returned_loan_left_out(client, db, reader):
    loan = borrow(client, reader, make_book(db).id).json()
    assert return_loan(client, reader, loan["loan_id"]).status_code == 200
    return {"open_loans": []}


def _status_other_readers_loan_hidden(client, db, reader):  # AUTH-06
    assert borrow(client, make_reader(db, "mage", WITHIN_HALL_HOURS), make_book(db).id).status_code == 201
    return {"open_loans": []}


def _status_overdue(days_past_due: int, overdue: bool):  # 0 days: due today, fine until 00:00:00 (OVD-03)
    def setup(client, db, reader):
        loan = borrow(client, reader, make_book(db).id).json()
        age_loan_past_due(db, loan["loan_id"], days_past_due=days_past_due)
        return {"blocked": overdue, "overdue_flags": [overdue]}  # OVD-01, OVD-04

    return setup


def _status_active_session(client, db, reader):
    grimoire = make_grimoire(db)
    session = start_session(client, reader, grimoire.id).json()
    return {
        "active_session": {"session_id": session["session_id"], "item_id": grimoire.id, "ends_at": session["ends_at"]}
    }


def _status_session_boundary(seconds_before_end: int, shown: bool):  # same boundary as GRM-05
    def setup(client, db, reader):
        session = start_session(client, reader, make_grimoire(db).id).json()
        reader.clock_time = datetime.fromisoformat(session["ends_at"]) - timedelta(seconds=seconds_before_end)
        db.commit()
        return {"session_shown": shown}

    return setup


@pytest.mark.parametrize(
    "arrange",
    [
        pytest.param(_status_nothing, id="nothing-going-on"),
        pytest.param(_status_open_loan, id="open-loan-with-due-date"),
        pytest.param(_status_returned_loan_left_out, id="returned-loan-left-out"),
        pytest.param(_status_other_readers_loan_hidden, id="only-own-loans"),
        pytest.param(_status_overdue(0, False), id="due-today-not-overdue"),
        pytest.param(_status_overdue(1, True), id="due-yesterday-blocked"),
        pytest.param(_status_active_session, id="active-session"),
        pytest.param(_status_session_boundary(1, True), id="session-1s-before-end"),
        pytest.param(_status_session_boundary(0, False), id="session-at-its-end"),
    ],
)
def test_reader_status(client, db, arrange):  # CAT-06
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    expected = arrange(client, db, reader)

    response = my_status(client, reader)

    assert response.status_code == 200
    body = response.json()
    validate(body, schema_for(STATUS_PATH, "get", 200))
    view = {
        **body,
        "overdue_flags": [loan["overdue"] for loan in body["open_loans"]],
        "session_shown": body["active_session"] is not None,
    }
    assert {key: view[key] for key in expected} == expected
