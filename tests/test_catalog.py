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


def schema_of(status_code: int) -> dict:
    return schema_for(ITEMS_PATH, "post", status_code)


@pytest.mark.parametrize(
    ("kind", "expected_copies"),
    [
        ("book", 2),  # CAT-05
        ("grimoire", 1),  # CAT-05
    ],
)
def test_librarian_adds_an_item(client, db, kind, expected_copies):  # CAT-01, CAT-03
    librarian = make_librarian(db)

    response = add_item(client, librarian, f"Test {kind}", kind)

    assert response.status_code == 201
    validate(response.json(), schema_of(201))
    body = response.json()
    assert body["kind"] == kind
    assert body["copies"] == expected_copies


def test_reader_cannot_add_an_item(client, db):  # CC-42, CAT-03, AUTH-05
    reader = make_reader(db, "mage")

    response = add_item(client, reader, "Forbidden Tome", "book")

    assert_error_response(response, 403, ITEMS_PATH, "post", expected_fragment="librarian")


def item_count(db, item_id: int) -> int:
    return db.query(Item).filter_by(id=item_id).count()


# --- CAT-02: any authenticated user can view the catalog ----------------------


@pytest.mark.parametrize("make_viewer", [make_reader, make_librarian], ids=["reader", "librarian"])
def test_any_authenticated_user_sees_the_items_in_the_catalog(client, db, make_viewer):  # CAT-02
    librarian = make_librarian(db)
    added = [
        add_item(client, librarian, "A Book", "book").json(),
        add_item(client, librarian, "A Grimoire", "grimoire").json(),
    ]

    response = list_items(client, make_viewer(db))

    assert response.status_code == 200
    validate(response.json(), schema_for(ITEMS_PATH, "get", 200))
    assert response.json() == added  # same items, same fields, in the order they were added


def test_empty_catalog_is_an_empty_list(client, db):  # CAT-02
    response = list_items(client, make_reader(db))

    assert response.status_code == 200
    assert response.json() == []


# --- CAT-04: removing an item -------------------------------------------------


def test_librarian_removes_an_item_nothing_is_holding(client, db):  # CAT-04
    librarian = make_librarian(db)
    item = add_item(client, librarian, "Doomed Tome", "book").json()

    response = remove_item(client, librarian, item["item_id"])

    assert response.status_code == 200
    validate(response.json(), schema_for(ITEM_PATH, "delete", 200))
    assert response.json() == {"item_id": item["item_id"], "title": item["title"], "kind": item["kind"]}
    assert item_count(db, item["item_id"]) == 0
    assert list_items(client, librarian).json() == []  # and it is gone from the catalog view too


def test_removal_rejected_while_any_copy_is_on_loan(client, db):  # CAT-04: books have 2 copies, one on loan is enough
    librarian = make_librarian(db)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = add_item(client, librarian, "Borrowed Tome", "book").json()
    assert borrow(client, reader, book["item_id"]).status_code == 201

    response = remove_item(client, librarian, book["item_id"])

    assert_error_response(response, 409, ITEM_PATH, "delete", expected_fragment="on loan")
    assert item_count(db, book["item_id"]) == 1


def test_item_can_be_removed_once_its_loan_is_returned(client, db):  # CAT-04
    librarian = make_librarian(db)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = add_item(client, librarian, "Returned Tome", "book").json()
    loan = borrow(client, reader, book["item_id"]).json()
    assert remove_item(client, librarian, book["item_id"]).status_code == 409

    assert return_loan(client, reader, loan["loan_id"]).status_code == 200
    response = remove_item(client, librarian, book["item_id"])

    assert response.status_code == 200
    assert item_count(db, book["item_id"]) == 0


@pytest.mark.parametrize(
    ("seconds_before_end", "removal_allowed"),
    [
        (1, False),  # one second before the session ends: still in an active session
        (0, True),  # exactly at its end: the session is over (same boundary as GRM-05)
    ],
)
def test_grimoire_removal_boundary_at_the_end_of_a_session(client, db, seconds_before_end, removal_allowed):  # CAT-04
    """The librarian has no clock of their own, so their Now is now_for(librarian): real
    time unless their clock_time is set. Pinning it here makes the boundary exact."""
    librarian = make_librarian(db)
    mage = make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire = add_item(client, librarian, "Busy Grimoire", "grimoire").json()
    session = start_session(client, mage, grimoire["item_id"]).json()
    librarian.clock_time = datetime.fromisoformat(session["ends_at"]) - timedelta(seconds=seconds_before_end)
    db.commit()

    response = remove_item(client, librarian, grimoire["item_id"])

    if removal_allowed:
        assert response.status_code == 200
        assert item_count(db, grimoire["item_id"]) == 0
    else:
        assert_error_response(response, 409, ITEM_PATH, "delete", expected_fragment="active session")
        assert item_count(db, grimoire["item_id"]) == 1


def test_reader_cannot_remove_an_item(client, db):  # CAT-04, AUTH-05
    librarian = make_librarian(db)
    book = add_item(client, librarian, "Protected Tome", "book").json()

    response = remove_item(client, make_reader(db, "mage"), book["item_id"])

    assert_error_response(response, 403, ITEM_PATH, "delete", expected_fragment="librarian")
    assert item_count(db, book["item_id"]) == 1


def test_removing_a_nonexistent_item_is_rejected(client, db):  # CAT-04
    response = remove_item(client, make_librarian(db), NONEXISTENT_ITEM_ID)

    assert_error_response(response, 404, ITEM_PATH, "delete", expected_fragment="Item")


def test_reader_rejected_even_for_a_nonexistent_item_when_removing(client, db):
    """Role is checked before the lookup, as on every other role-gated endpoint."""
    response = remove_item(client, make_reader(db, "mage"), NONEXISTENT_ITEM_ID)

    assert_error_response(response, 403, ITEM_PATH, "delete", expected_fragment="librarian")


# --- CAT-06: a reader's own status --------------------------------------------


def test_status_of_a_reader_with_nothing_going_on(client, db):  # CAT-06
    response = my_status(client, make_reader(db, "mage", WITHIN_HALL_HOURS))

    assert response.status_code == 200
    validate(response.json(), schema_for(STATUS_PATH, "get", 200))
    assert response.json() == {"blocked": False, "open_loans": [], "active_session": None}


def test_status_lists_open_loans_with_their_due_dates(client, db):  # CAT-06
    librarian = make_librarian(db)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = add_item(client, librarian, "Open Tome", "book").json()
    loan = borrow(client, reader, book["item_id"]).json()

    response = my_status(client, reader)

    assert response.status_code == 200
    validate(response.json(), schema_for(STATUS_PATH, "get", 200))
    assert response.json()["open_loans"] == [
        {"loan_id": loan["loan_id"], "item_id": book["item_id"], "due_at": loan["due_at"], "overdue": False}
    ]


def test_status_leaves_out_returned_loans(client, db):  # CAT-06
    librarian = make_librarian(db)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = add_item(client, librarian, "Gone Tome", "book").json()
    loan = borrow(client, reader, book["item_id"]).json()
    assert return_loan(client, reader, loan["loan_id"]).status_code == 200

    assert my_status(client, reader).json()["open_loans"] == []


def test_status_shows_only_the_readers_own_loans(client, db):  # CAT-06, AUTH-06
    librarian = make_librarian(db)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    other = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = add_item(client, librarian, "Someone Elses Tome", "book").json()
    assert borrow(client, other, book["item_id"]).status_code == 201

    assert my_status(client, reader).json()["open_loans"] == []


@pytest.mark.parametrize(
    ("days_past_due", "overdue_and_blocked"),
    [
        (0, False),  # due today: still fine until 00:00:00 tomorrow (OVD-03)
        (1, True),  # due yesterday: overdue, so the reader is blocked (OVD-01, OVD-04)
    ],
)
def test_status_overdue_flag_and_block_state(client, db, days_past_due, overdue_and_blocked):  # CAT-06
    librarian = make_librarian(db)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = add_item(client, librarian, "Aging Tome", "book").json()
    loan = borrow(client, reader, book["item_id"]).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=days_past_due)

    body = my_status(client, reader).json()

    assert body["blocked"] is overdue_and_blocked
    assert [entry["overdue"] for entry in body["open_loans"]] == [overdue_and_blocked]


def test_status_shows_the_active_session(client, db):  # CAT-06
    librarian = make_librarian(db)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire = add_item(client, librarian, "Live Grimoire", "grimoire").json()
    session = start_session(client, reader, grimoire["item_id"]).json()

    response = my_status(client, reader)

    validate(response.json(), schema_for(STATUS_PATH, "get", 200))
    assert response.json()["active_session"] == {
        "session_id": session["session_id"],
        "item_id": grimoire["item_id"],
        "ends_at": session["ends_at"],
    }


@pytest.mark.parametrize(
    ("seconds_before_end", "session_shown"),
    [
        (1, True),  # one second before it ends: still active
        (0, False),  # exactly at its end: over (same boundary as GRM-05)
    ],
)
def test_status_session_boundary_at_its_end(client, db, seconds_before_end, session_shown):  # CAT-06
    librarian = make_librarian(db)
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire = add_item(client, librarian, "Fading Grimoire", "grimoire").json()
    session = start_session(client, reader, grimoire["item_id"]).json()
    reader.clock_time = datetime.fromisoformat(session["ends_at"]) - timedelta(seconds=seconds_before_end)
    db.commit()

    body = my_status(client, reader).json()

    assert (body["active_session"] is not None) is session_shown


def test_librarian_has_no_status(client, db):  # CAT-06, AUTH-05
    response = my_status(client, make_librarian(db))

    assert_error_response(response, 403, STATUS_PATH, "get", expected_fragment="readers")
