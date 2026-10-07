"""End-to-end UI flows (DEC-32): a real browser against the real application.

Only the few key flows live here. Rules and boundaries are checked at the API level and are
not repeated through the page. Setup (readers, items, clocks) goes straight to the database
(DEC-59); the page is used only for what the test is about. Selectors and clicks live in
tests/ui/pages (Page Object Model); the expectations stay in the tests.
"""
from playwright.sync_api import expect

from app.models import GrimoireSession, Loan, Token
from app.routers.catalog import COPIES_BY_KIND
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
from tests.ui.pages.library_page import LibraryPage


def test_reader_signs_in_and_sees_the_catalog(login_page, db):
    # UI flow 1: login, catalog. AUTH-02
    book = make_book(db)
    reader = make_reader(db)

    library = login_page.open().sign_in_as(reader)

    expect(library.catalog_item(book.title)).to_be_visible()
    expect(library.catalog_item(book.title)).to_contain_text(f"copies: {COPIES_BY_KIND['book']}")
    expect(library.loans).to_have_count(0)
    # Backend: the sign-in through the form issued exactly one token, for this reader (as in
    # test_login_success_and_unique_token_issuance). The page keeps the token in memory only.
    assert db.query(Token).filter_by(user_id=reader.id).count() == 1


def test_reader_borrows_a_book(sign_in, db):
    # UI flow 2: borrowing; the due date comes from the loan-term rule for the reader's level.
    # LOAN-01, LOAN-04
    make_book(db)  # takes item id 1, so the borrowed book is item 2 while its loan is loan 1:
    book = make_book(db)  # the row must show the item, not the loan
    reader = make_reader(db, level="mage", clock_time=WITHIN_HALL_HOURS)

    library = sign_in(reader)
    library.borrow(book.title)

    expect(library.message).to_have_text(LibraryPage.BORROWED)
    expect(library.loans).to_have_count(1)
    expect(library.loan_of_item(book.id)).to_contain_text(due_date(WITHIN_HALL_HOURS, "mage").isoformat())
    # Backend: the stored loan is the reader's, for the item (not for the loan id), still open.
    stored = db.query(Loan).filter_by(reader_id=reader.id).one()
    assert stored.item_id == book.id
    assert stored.borrowed_at == WITHIN_HALL_HOURS
    assert stored.due_at == due_date(WITHIN_HALL_HOURS, "mage")
    assert stored.returned_at is None


def test_rejection_reason_is_shown_on_the_page(sign_in, db):
    # UI flow 3: LOAN-10, LOAN-11. The reader sees the reason, and no loan appears.
    book = make_book(db)
    reader = make_reader(db, clock_time=OUTSIDE_HALL_HOURS)

    library = sign_in(reader)
    with library.waiting_for_refresh():  # a count of 0 is true before the refresh has been rendered
        library.borrow(book.title)

    expect(library.message).to_have_text(hours_rejection(OUTSIDE_HALL_HOURS))
    expect(library.loans).to_have_count(0)
    # Backend: the refusal wrote nothing, so the empty list on the page is not just hidden rows.
    assert db.query(Loan).count() == 0


def test_mage_starts_a_grimoire_session(sign_in, db):
    # UI flow 4: the session end comes from the session-length rule. GRM-01, GRM-02
    grimoire = make_grimoire(db)
    reader = make_reader(db, level="mage", clock_time=WITHIN_HALL_HOURS)

    library = sign_in(reader)
    library.start_session(grimoire.title)

    expect(library.message).to_have_text(LibraryPage.SESSION_STARTED)
    expect(library.active_session).to_contain_text(session_end(WITHIN_HALL_HOURS).isoformat())
    # Backend: one stored session of this reader for the grimoire, with the rule's start and end.
    stored = db.query(GrimoireSession).filter_by(reader_id=reader.id).one()
    assert stored.item_id == grimoire.id
    assert stored.started_at == WITHIN_HALL_HOURS
    assert stored.ends_at == session_end(WITHIN_HALL_HOURS)


def test_reader_returns_a_book(sign_in, client, db):
    # UI flow 5: the loan is created through the API helper, the return through the page. LOAN-06
    book = make_book(db)
    reader = make_reader(db, level="mage", clock_time=WITHIN_HALL_HOURS)
    borrow(client, reader, book.id)

    library = sign_in(reader)
    expect(library.loan_of_item(book.id)).to_be_visible()
    library.return_loan(book.id)

    expect(library.message).to_have_text(LibraryPage.RETURNED)
    expect(library.loans).to_have_count(0)  # the row was there before the click, so 0 is a real change
    # Backend: the loan is kept and closed at the reader's clock, not deleted (as in the API test
    # of LOAN-06).
    stored = db.query(Loan).filter_by(reader_id=reader.id).one()
    assert stored.item_id == book.id
    assert stored.returned_at == WITHIN_HALL_HOURS
