"""GRM-10 (CC-19), the analogous LOAN-13 race, and the same-reader races (C3).

Kept in their own file, separate from the normal-flow test files: these need a
different technique (forcing two threads to actually overlap) and a different
kind of review than a boundary/negative-case test.

Each test patches a pure, already-imported rule function that runs right
after the race-sensitive read and right before the insert, so that whichever
request reaches it pauses there for a short, fixed window before deciding.
No two-way rendezvous (e.g. a barrier) is needed: on the fixed code, the
second request is already blocked earlier, waiting on the DB-level lock, so
it can never reach this point at the same time as the first — the pause is
harmless there. On unfixed code, nothing blocks the second request, so it
independently reaches the same point (having done its own read already) and
the pause reliably gives it enough time to do so before the first commits.
This is test-only instrumentation — no production code is touched.
"""

import time
from concurrent.futures import ThreadPoolExecutor

from app.models import GrimoireSession, Loan
from app.rules.loan import LEVEL_LIMITS
from app.routers import loans as loans_module
from app.routers import sessions as sessions_module

from .conftest import (
    WITHIN_HALL_HOURS,
    borrow,
    make_book,
    make_grimoire,
    make_reader,
    start_session,
)

# How long a request pauses right after reading "is this free?" and right
# before deciding to insert. Long enough that, on unfixed code, the other
# request's own (much faster) read reliably happens within this window too.
RACE_WINDOW_SECONDS = 0.2


def _delayed(original_fn):
    """Wrap a rule function to pause for RACE_WINDOW_SECONDS before delegating
    to the real function — see module docstring for why this doesn't need a
    two-way rendezvous."""

    def wrapped(*args, **kwargs):
        time.sleep(RACE_WINDOW_SECONDS)
        return original_fn(*args, **kwargs)

    return wrapped


def test_two_readers_racing_the_same_free_grimoire_exactly_one_wins(client, db, monkeypatch):  # CC-19, GRM-10
    mage_a = make_reader(db, "mage", WITHIN_HALL_HOURS)
    mage_b = make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire = make_grimoire(db)

    # busy_rejection runs immediately after the "is this grimoire busy" read,
    # right before the insert (see app/routers/sessions.py).
    monkeypatch.setattr(sessions_module, "busy_rejection", _delayed(sessions_module.busy_rejection))

    with ThreadPoolExecutor(max_workers=2) as pool:
        future_a = pool.submit(start_session, client, mage_a, grimoire.id)
        future_b = pool.submit(start_session, client, mage_b, grimoire.id)
        response_a = future_a.result(timeout=10)
        response_b = future_b.result(timeout=10)

    statuses = sorted([response_a.status_code, response_b.status_code])
    assert statuses == [201, 409], (response_a.json(), response_b.json())

    stored = db.query(GrimoireSession).filter_by(item_id=grimoire.id).all()
    assert len(stored) == 1  # exactly one session persisted, not two


def test_racing_different_grimoires_is_unaffected_by_the_lock(client, db, monkeypatch):
    """Both requests still succeed with two different grimoires.

    This is not proof that the lock is per-grimoire rather than global (M2): SQLite
    takes a write lock on the whole database for any UPDATE, so the two requests here
    would also both succeed under a global lock, only slower, and this test does not
    measure timing. The code intends a per-row lock (GRM-04, CC-14; see app/locks.py),
    but that can only be told apart from a global one on PostgreSQL, which this suite
    does not run against (see docs/design.md section 2, DEC-20).
    """
    mage_a = make_reader(db, "mage", WITHIN_HALL_HOURS)
    mage_b = make_reader(db, "mage", WITHIN_HALL_HOURS)
    grimoire_1 = make_grimoire(db)
    grimoire_2 = make_grimoire(db)

    monkeypatch.setattr(sessions_module, "busy_rejection", _delayed(sessions_module.busy_rejection))

    with ThreadPoolExecutor(max_workers=2) as pool:
        future_a = pool.submit(start_session, client, mage_a, grimoire_1.id)
        future_b = pool.submit(start_session, client, mage_b, grimoire_2.id)
        response_a = future_a.result(timeout=10)
        response_b = future_b.result(timeout=10)

    assert response_a.status_code == 201
    assert response_b.status_code == 201


def test_two_readers_racing_the_last_copy_of_a_book_exactly_one_wins(client, db, monkeypatch):
    """Same mechanism as GRM-10, for the analogous LOAN-13 last-copy race
    (tracked alongside GRM-10 as the same class of bug in the project notes)."""
    apprentice_a = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    apprentice_b = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    book = make_book(db)  # 1 copy on loan below leaves exactly 1 copy free for the race

    already_on_loan_reader = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    borrow(client, already_on_loan_reader, book.id)  # book.copies (2) - 1 = 1 copy left

    # availability_rejection runs immediately after the free-copy-count read,
    # right before the insert (see app/routers/loans.py).
    monkeypatch.setattr(
        loans_module, "availability_rejection", _delayed(loans_module.availability_rejection)
    )

    with ThreadPoolExecutor(max_workers=2) as pool:
        future_a = pool.submit(borrow, client, apprentice_a, book.id)
        future_b = pool.submit(borrow, client, apprentice_b, book.id)
        response_a = future_a.result(timeout=10)
        response_b = future_b.result(timeout=10)

    statuses = sorted([response_a.status_code, response_b.status_code])
    assert statuses == [201, 409], (response_a.json(), response_b.json())

    stored = db.query(Loan).filter_by(item_id=book.id, returned_at=None).count()
    assert stored == 2  # the one pre-existing loan, plus exactly one winner of the race


# --- One reader against themselves (C3) --------------------------------------
# The locks above are per item, so two requests of the SAME reader for DIFFERENT
# items used to pass every per-reader check side by side. Each test below sends
# two such requests at once, pausing after the per-reader read like the tests above.


def _race(first, second):
    """Run two `(function, *args)` requests at the same moment and return both responses."""
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(*first), pool.submit(*second)]
        return [future.result(timeout=10) for future in futures]


def test_one_reader_racing_two_requests_for_the_same_book_gets_one_loan(client, db, monkeypatch):  # LOAN-12
    mage = make_reader(db, "mage", WITHIN_HALL_HOURS)
    book = make_book(db)
    # limit_rejection runs right after the "does this reader already hold it" read.
    monkeypatch.setattr(loans_module, "limit_rejection", _delayed(loans_module.limit_rejection))

    responses = _race((borrow, client, mage, book.id), (borrow, client, mage, book.id))

    assert sorted(r.status_code for r in responses) == [201, 409], [r.json() for r in responses]
    assert db.query(Loan).filter_by(reader_id=mage.id, item_id=book.id, returned_at=None).count() == 1


def test_one_reader_racing_two_books_one_below_the_limit_gets_only_one(client, db, monkeypatch):  # LOAN-02
    limit = LEVEL_LIMITS["apprentice"]
    apprentice = make_reader(db, "apprentice", WITHIN_HALL_HOURS)
    for _ in range(limit - 1):
        assert borrow(client, apprentice, make_book(db).id).status_code == 201
    first_book, second_book = make_book(db), make_book(db)
    # limit_rejection runs right after the "how many books does this reader hold" read.
    monkeypatch.setattr(loans_module, "limit_rejection", _delayed(loans_module.limit_rejection))

    responses = _race((borrow, client, apprentice, first_book.id), (borrow, client, apprentice, second_book.id))

    assert sorted(r.status_code for r in responses) == [201, 409], [r.json() for r in responses]
    assert db.query(Loan).filter_by(reader_id=apprentice.id, returned_at=None).count() == limit


def test_one_reader_racing_two_grimoires_gets_only_one_session(client, db, monkeypatch):  # GRM-06
    mage = make_reader(db, "mage", WITHIN_HALL_HOURS)
    first_grimoire, second_grimoire = make_grimoire(db), make_grimoire(db)
    # reader_busy_rejection runs right after the "is this reader already in a session" read.
    monkeypatch.setattr(
        sessions_module, "reader_busy_rejection", _delayed(sessions_module.reader_busy_rejection)
    )

    responses = _race((start_session, client, mage, first_grimoire.id), (start_session, client, mage, second_grimoire.id))

    assert sorted(r.status_code for r in responses) == [201, 409], [r.json() for r in responses]
    assert db.query(GrimoireSession).filter_by(reader_id=mage.id).count() == 1
