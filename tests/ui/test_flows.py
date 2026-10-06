"""End-to-end UI flows (DEC-32): a real browser against the real application.

Only the few key flows live here. Rules and boundaries are checked at the API level and are
not repeated through the page. Setup (readers, items, clocks) goes straight to the database
(DEC-59); the page is used only for what the test is about. Selectors and clicks live in
tests/ui/pages (Page Object Model); the expectations stay in the tests.
"""
from playwright.sync_api import expect

from app.rules.grimoire import session_end
from app.rules.loan import due_date, hours_rejection
from tests.conftest import (
    OUTSIDE_HALL_HOURS,
    WITHIN_HALL_HOURS,
    borrow,
    make_book,
    make_grimoire,
    make_reader,
)


def test_reader_signs_in_and_sees_the_catalog(login_page, db):
    # UI flow 1: login, catalog.
    book = make_book(db)
    reader = make_reader(db)

    library = login_page.open().sign_in_as(reader)

    expect(library.catalog_item(book.id)).to_contain_text(book.title)
    expect(library.loans).to_have_count(0)


def test_reader_borrows_a_book(login_page, db):
    # UI flow 2: borrowing; the due date comes from the loan-term rule for the reader's level.
    book = make_book(db)
    reader = make_reader(db, level="mage", clock_time=WITHIN_HALL_HOURS)

    library = login_page.open().sign_in_as(reader)
    library.borrow(book.id)

    expect(library.loans).to_have_count(1)
    expect(library.loans.first).to_contain_text(due_date(WITHIN_HALL_HOURS, "mage").isoformat())


def test_rejection_reason_is_shown_on_the_page(login_page, db):
    # UI flow 3: LOAN-10, LOAN-11. The reader sees the reason, and no loan appears.
    book = make_book(db)
    reader = make_reader(db, clock_time=OUTSIDE_HALL_HOURS)

    library = login_page.open().sign_in_as(reader)
    library.borrow(book.id)

    expect(library.message).to_have_text(hours_rejection(OUTSIDE_HALL_HOURS))
    expect(library.loans).to_have_count(0)


def test_mage_starts_a_grimoire_session(login_page, db):
    # UI flow 4: the session end comes from the session-length rule.
    grimoire = make_grimoire(db)
    reader = make_reader(db, level="mage", clock_time=WITHIN_HALL_HOURS)

    library = login_page.open().sign_in_as(reader)
    library.start_session(grimoire.id)

    expect(library.active_session).to_contain_text(session_end(WITHIN_HALL_HOURS).isoformat())


def test_reader_returns_a_book(login_page, client, db):
    # UI flow 5: the loan is created through the API helper, the return through the page.
    book = make_book(db)
    reader = make_reader(db, level="mage", clock_time=WITHIN_HALL_HOURS)
    loan_id = borrow(client, reader, book.id).json()["loan_id"]

    library = login_page.open().sign_in_as(reader)
    expect(library.loan(loan_id)).to_be_visible()
    library.return_loan(loan_id)

    expect(library.loans).to_have_count(0)
