"""GRM-10 (CC-19) and the analogous LOAN-13 race.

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
    """The lock is per-grimoire (Item.id), not global: GRM-04's per-grimoire limit
    (CC-14) must still allow two readers to race two *different* grimoires and
    both win, even with the same synchronization forcing them to overlap."""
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
