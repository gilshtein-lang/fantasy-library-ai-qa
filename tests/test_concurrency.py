"""GRM-10 (CC-19), LOAN-13, same-reader races (C3) and admin-vs-user races (F1).

Each case pauses one already-imported rule function right after the race-sensitive read
(see `Race.target`), then fires two overlapping requests and checks the invariant the
requirement protects. On fixed code the second request is blocked earlier by the DB lock, so
the pause is harmless; on unfixed code it lets the second request do its own read in the gap.
Test-only instrumentation: no production code is touched.
"""

import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from types import ModuleType
from typing import Callable

import pytest

from app.models import GrimoireSession, Item, Loan, User
from app.routers import catalog as catalog_module
from app.routers import levels as levels_module
from app.routers import loans as loans_module
from app.routers import sessions as sessions_module
from app.rules.loan import LEVEL_LIMITS

from .conftest import (
    WITHIN_HALL_HOURS,
    borrow,
    login,
    make_book,
    make_grimoire,
    make_librarian,
    make_reader,
    return_loan,
    start_session,
)

RACE_WINDOW_SECONDS = 0.2
RACE_HEAD_START_SECONDS = RACE_WINDOW_SECONDS / 4
BOOK_COPIES = catalog_module.COPIES_BY_KIND["book"]


@dataclass
class Race:
    target: tuple[ModuleType, str]  # rule function paused right after the race-sensitive read
    first: Callable
    second: Callable
    check: Callable  # (db, responses) -> None; asserts the stored invariant
    statuses: list[int] | None = None  # exact sorted status codes, when both outcomes are fixed
    refused: tuple[int, ...] = ()  # else: exactly one response must carry one of these codes
    head_start: float = 0.0  # second request starts later, so it arrives while the first is paused


def _delayed(original_fn):
    def wrapped(*args, **kwargs):
        time.sleep(RACE_WINDOW_SECONDS)
        return original_fn(*args, **kwargs)

    return wrapped


def _run(first, second, second_starts_after=0.0):
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(first)]
        time.sleep(second_starts_after)
        futures.append(pool.submit(second))
        return [future.result(timeout=10) for future in futures]


def _request(client, method, path, token, **kwargs):
    """Tokens are issued BEFORE the race: on SQLite a login write would hold the request back
    at the login and it would never reach the lock under test."""
    return client.request(method, path, headers={"Authorization": f"Bearer {token}"}, **kwargs)


def _count(query, expected):
    def check(db, responses):
        assert query(db) == expected, [r.json() for r in responses]

    return check


# --- Cases: exactly one winner ---------------------------------------------------


def _two_readers_one_grimoire(client, db):  # GRM-10, CC-19
    a, b = make_reader(db, "mage", WITHIN_HALL_HOURS), make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire = make_grimoire(db)
    return Race(
        (sessions_module, "busy_rejection"),
        partial(start_session, client, a, grimoire.id),
        partial(start_session, client, b, grimoire.id),
        _count(lambda db: db.query(GrimoireSession).filter_by(item_id=grimoire.id).count(), 1),
        statuses=[201, 409],
    )


def _two_readers_different_grimoires(client, db):  # GRM-04: unaffected by the lock (per-row vs global only provable on PostgreSQL, DEC-20)
    a, b = make_reader(db, "mage", WITHIN_HALL_HOURS), make_reader(db, "mage", WITHIN_HALL_HOURS)
    g1, g2 = make_grimoire(db), make_grimoire(db)
    return Race(
        (sessions_module, "busy_rejection"),
        partial(start_session, client, a, g1.id),
        partial(start_session, client, b, g2.id),
        _count(lambda db: db.query(GrimoireSession).count(), 2),
        statuses=[201, 201],
    )


def _two_readers_last_copy(client, db):  # LOAN-13
    a, b = make_reader(db, "apprentice", WITHIN_HALL_HOURS), make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    book = make_book(db)
    for _ in range(BOOK_COPIES - 1):
        borrow(client, make_reader(db, "apprentice", WITHIN_HALL_HOURS), book.id)
    return Race(
        (loans_module, "availability_rejection"),
        partial(borrow, client, a, book.id),
        partial(borrow, client, b, book.id),
        _count(lambda db: db.query(Loan).filter_by(item_id=book.id, returned_at=None).count(), BOOK_COPIES),
        statuses=[201, 409],
    )


def _one_reader_same_book_twice(client, db):  # LOAN-12
    reader, book = make_reader(db, "mage", WITHIN_HALL_HOURS), make_book(db)
    return Race(
        (loans_module, "limit_rejection"),
        partial(borrow, client, reader, book.id),
        partial(borrow, client, reader, book.id),
        _count(lambda db: db.query(Loan).filter_by(reader_id=reader.id, item_id=book.id, returned_at=None).count(), 1),
        statuses=[201, 409],
    )


def _one_reader_two_books_one_below_limit(client, db):  # LOAN-02
    limit = LEVEL_LIMITS["apprentice"]
    reader = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    for _ in range(limit - 1):
        assert borrow(client, reader, make_book(db).id).status_code == 201
    b1, b2 = make_book(db), make_book(db)
    return Race(
        (loans_module, "limit_rejection"),
        partial(borrow, client, reader, b1.id),
        partial(borrow, client, reader, b2.id),
        _count(lambda db: db.query(Loan).filter_by(reader_id=reader.id, returned_at=None).count(), limit),
        statuses=[201, 409],
    )


def _one_reader_two_grimoires(client, db):  # GRM-06
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    g1, g2 = make_grimoire(db), make_grimoire(db)
    return Race(
        (sessions_module, "reader_busy_rejection"),
        partial(start_session, client, reader, g1.id),
        partial(start_session, client, reader, g2.id),
        _count(lambda db: db.query(GrimoireSession).filter_by(reader_id=reader.id).count(), 1),
        statuses=[201, 409],
    )


def _same_loan_returned_twice(client, db):  # LOAN-07
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    loan_id = borrow(client, reader, make_book(db).id).json()["loan_id"]
    return Race(
        (loans_module, "now_for"),
        partial(return_loan, client, reader, loan_id),
        partial(return_loan, client, reader, loan_id),
        _count(lambda db: db.query(Loan).filter_by(id=loan_id, returned_at=None).count(), 0),
        statuses=[200, 404],
    )


# --- Cases: one request changes what the other just read -------------------------


def _downgrade_vs_borrow(client, db):  # LVL-05, LVL-06
    new_limit = LEVEL_LIMITS["apprentice"]
    reader = make_reader(db, "mage", WITHIN_HALL_HOURS)
    for _ in range(new_limit):
        assert borrow(client, reader, make_book(db).id).status_code == 201
    extra_book = make_book(db)
    librarian_token, reader_token = login(client, make_librarian(db)), login(client, reader)

    def never_above_new_limit(db, responses):
        level = db.get(User, reader.id).level
        open_loans = db.query(Loan).filter_by(reader_id=reader.id, returned_at=None).count()
        assert open_loans <= LEVEL_LIMITS[level], (level, open_loans, [r.json() for r in responses])

    return Race(
        (levels_module, "level_change_rejection"),
        partial(_request, client, "PATCH", f"/readers/{reader.id}/level", librarian_token, json={"level": "apprentice"}),
        partial(_request, client, "POST", "/me/loans", reader_token, json={"item_id": extra_book.id}),
        never_above_new_limit,
        refused=(409,),
        head_start=RACE_HEAD_START_SECONDS,
    )


def _removal_vs_creation(make_item, create_path, held_model):  # CAT-04
    def build(client, db):
        reader, item, librarian = make_reader(db, "mage", WITHIN_HALL_HOURS), make_item(db), make_librarian(db)
        librarian_token, reader_token = login(client, librarian), login(client, reader)

        def nothing_held_on_a_removed_item(db, responses):
            for row in db.query(held_model).all():
                assert db.get(Item, row.item_id) is not None, [r.json() for r in responses]

        return Race(
            (catalog_module, "removal_rejection"),
            partial(_request, client, "DELETE", f"/items/{item.id}", librarian_token),
            partial(_request, client, "POST", create_path, reader_token, json={"item_id": item.id}),
            nothing_held_on_a_removed_item,
            refused=(409, 404),  # removal refused (409) or creation refused (404)
            head_start=RACE_HEAD_START_SECONDS,
        )

    return build


@pytest.mark.parametrize(
    "build",
    [
        pytest.param(_two_readers_one_grimoire, id="two-readers-one-grimoire"),
        pytest.param(_two_readers_different_grimoires, id="two-readers-different-grimoires"),
        pytest.param(_two_readers_last_copy, id="two-readers-last-copy"),
        pytest.param(_one_reader_same_book_twice, id="one-reader-same-book-twice"),
        pytest.param(_one_reader_two_books_one_below_limit, id="one-reader-two-books-below-limit"),
        pytest.param(_one_reader_two_grimoires, id="one-reader-two-grimoires"),
        pytest.param(_same_loan_returned_twice, id="same-loan-returned-twice"),
        pytest.param(_downgrade_vs_borrow, id="downgrade-vs-borrow"),
        pytest.param(_removal_vs_creation(make_book, "/me/loans", Loan), id="remove-book-vs-borrow"),
        pytest.param(
            _removal_vs_creation(make_grimoire, "/me/sessions", GrimoireSession), id="remove-grimoire-vs-session"
        ),
    ],
)
def test_overlapping_requests_keep_the_stored_invariant(client, db, monkeypatch, build):
    race = build(client, db)
    module, name = race.target
    monkeypatch.setattr(module, name, _delayed(getattr(module, name)))

    responses = _run(race.first, race.second, race.head_start)

    if race.statuses is not None:
        assert sorted(r.status_code for r in responses) == race.statuses, [r.json() for r in responses]
    if race.refused:
        assert sum(r.status_code in race.refused for r in responses) == 1, [r.json() for r in responses]
    db.expire_all()
    race.check(db, responses)
