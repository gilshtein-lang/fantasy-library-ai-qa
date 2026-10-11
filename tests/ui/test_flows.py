"""End-to-end UI flows (DEC-32): a real browser against the real application.

Only the few key flows live here. Rules and boundaries are checked at the API level and are
not repeated through the page. Setup (readers, items, clocks) goes straight to the database
(DEC-59); the page is used only for what the test is about. Selectors and clicks live in
tests/ui/pages (Page Object Model); the expectations stay in the tests.
"""
from typing import Callable

from fastapi.testclient import TestClient
from playwright.sync_api import expect
from sqlalchemy.orm import Session

from app.models import GrimoireSession, Loan, Token, User
from app.routers.catalog import COPIES_BY_KIND
from app.rules.grimoire import session_end
from app.rules.loan import due_date, hours_rejection
from tests.conftest import (
    OUTSIDE_HALL_HOURS,
    WITHIN_HALL_HOURS,
    borrow,
    make_book,
    make_grimoire,
    make_librarian,
    make_reader,
)
from tests.ui.pages.library_page import LibraryPage
from tests.ui.pages.login_page import LoginPage


def test_reader_signs_in_and_sees_the_catalog(login_page: LoginPage, db: Session) -> None:
    # UI flow 1: login, catalog, the token kept out of browser storage. AUTH-02, design.md section 8
    book = make_book(db)
    reader = make_reader(db)

    library = login_page.open().sign_in_as(reader)

    expect(library.catalog_item(book.title)).to_be_visible()
    expect(library.catalog_item(book.title)).to_contain_text(
        LibraryPage.copies_text(COPIES_BY_KIND["book"])
    )
    # The book's row has its action button (one Borrow button, counted in the row, so other rows
    # in the catalog do not matter). This is the pair of the librarian's flow 6, which asserts
    # that a librarian's catalog has none.
    expect(library.borrow_button(book.title)).to_be_visible()
    expect(library.row_buttons(book.title)).to_have_count(1)
    expect(library.loans).to_have_count(0)
    expect(library.active_session).to_have_text(LibraryPage.NO_ACTIVE_SESSION)
    # The sign-in form is gone once the reader is in (the pair of flow 9, where it comes back).
    expect(login_page.sign_in_button).to_be_hidden()
    # The page used the token (it loaded the status) and wrote it nowhere in the browser.
    assert library.browser_storage_keys() == []
    # Backend: the sign-in through the form issued exactly one token, for this reader (as in
    # test_login_success_and_unique_token_issuance).
    assert db.query(Token).filter_by(user_id=reader.id).count() == 1


def test_reader_borrows_a_book(sign_in: Callable[[User], LibraryPage], db: Session) -> None:
    # UI flow 2: borrowing; the due date comes from the loan-term rule for the reader's level.
    # LOAN-01, LOAN-04
    make_book(db)  # takes item id 1, so the borrowed book is item 2 while its loan is loan 1:
    book = make_book(db)  # the row must show the item, not the loan
    reader = make_reader(db, level="mage", clock_time=WITHIN_HALL_HOURS)

    library = sign_in(reader)
    library.borrow(book.title)

    expect(library.message).to_have_text(LibraryPage.BORROWED)
    expect(library.loans).to_have_count(1)
    due = due_date(WITHIN_HALL_HOURS, reader.level)
    expect(library.loan_of_item(book.id)).to_contain_text(due.isoformat())
    # Backend: the stored loan is the reader's, for the item (not for the loan id), still open.
    stored = db.query(Loan).filter_by(reader_id=reader.id).one()
    assert stored.item_id == book.id
    assert stored.borrowed_at == WITHIN_HALL_HOURS
    assert stored.due_at == due_date(WITHIN_HALL_HOURS, reader.level)
    assert stored.returned_at is None


def test_rejection_reason_is_shown_on_the_page(sign_in: Callable[[User], LibraryPage], db: Session) -> None:
    # UI flow 3: LOAN-10, LOAN-11. The reader sees the reason, and no loan appears.
    book = make_book(db)
    reader = make_reader(db, clock_time=OUTSIDE_HALL_HOURS)

    library = sign_in(reader)
    with library.waiting_for_refresh():  # a count of 0 is true before the refresh has been rendered
        library.borrow(book.title)

    expect(library.message).to_have_text(hours_rejection(OUTSIDE_HALL_HOURS))
    expect(library.loans).to_have_count(0)
    # Backend: the refusal wrote nothing, so the empty list on the page is not just hidden rows.
    assert db.query(Loan).filter_by(reader_id=reader.id).count() == 0


def test_mage_starts_a_grimoire_session(sign_in: Callable[[User], LibraryPage], db: Session) -> None:
    # UI flow 4: the session end comes from the session-length rule. GRM-01, GRM-02
    grimoire = make_grimoire(db)
    reader = make_reader(db, level="mage", clock_time=WITHIN_HALL_HOURS)

    library = sign_in(reader)
    expect(library.start_session_button(grimoire.title)).to_be_visible()
    library.start_session(grimoire.title)

    expect(library.message).to_have_text(LibraryPage.SESSION_STARTED)
    expect(library.active_session).to_contain_text(session_end(WITHIN_HALL_HOURS).isoformat())
    # Backend: one stored session of this reader for the grimoire, with the rule's start and end.
    stored = db.query(GrimoireSession).filter_by(reader_id=reader.id).one()
    assert stored.item_id == grimoire.id
    assert stored.started_at == WITHIN_HALL_HOURS
    assert stored.ends_at == session_end(WITHIN_HALL_HOURS)


def test_reader_returns_a_book(
    sign_in: Callable[[User], LibraryPage], client: TestClient, db: Session
) -> None:
    # UI flow 5: the loan is created through the API helper, the return through the page. LOAN-06
    make_book(db)  # takes item id 1, so the returned book is item 2 while its loan is loan 1:
    book = make_book(db)  # the Return button must send the loan id, not the item id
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


def test_librarian_signs_in_and_sees_the_catalog_without_a_status(login_page: LoginPage, db: Session) -> None:
    # UI flow 6: the librarian's view. AUTH-02, CAT-02, AUTH-05 (a librarian has no status and no
    # reader's buttons).
    # The same catalog check as flow 1 shows the sign-in worked, so the hidden status block below
    # is not just a page that failed to load.
    book = make_book(db)
    grimoire = make_grimoire(db)
    librarian = make_librarian(db)

    library = login_page.open().sign_in_as(librarian)

    expect(library.catalog_item(book.title)).to_contain_text(
        LibraryPage.copies_text(COPIES_BY_KIND["book"])
    )
    expect(library.catalog_item(grimoire.title)).to_be_visible()
    # A librarian does not borrow or start sessions (spec section 3): no row has a Borrow or a
    # Start session button. Flow 1 asserts that a reader's catalog has its button (flows 2 and 4
    # click them), so this is not a page that never shows buttons.
    expect(library.catalog_buttons).to_have_count(0)
    # The sign-in wait returned after the page's refresh finished, so "hidden" is a real result.
    expect(library.status_heading).to_be_hidden()
    # The page asked for the status and was refused (403); it shows no message for that.
    expect(library.message).to_have_text("")
    # Backend: the sign-in issued exactly one token, for this librarian.
    assert db.query(Token).filter_by(user_id=librarian.id).count() == 1


def expect_nothing_to_work_with(library: LibraryPage, title: str) -> None:
    """After a failed request the page shows the error and offers nothing but Sign out."""
    expect(library.message).to_have_text(LibraryPage.REQUEST_FAILED)
    expect(library.catalog_heading).to_be_hidden()
    expect(library.catalog_item(title)).to_have_count(0)
    expect(library.catalog_buttons).to_have_count(0)
    expect(library.status_heading).to_be_hidden()
    expect(library.sign_out_button).to_be_visible()


def test_failed_status_leaves_the_role_unknown_and_shows_the_error(login_page: LoginPage, db: Session) -> None:
    # UI flow 7: design.md section 8 (the page shows the reason of a failure). AUTH-02, AUTH-05.
    # When the status cannot be loaded the page does not guess the role: a reader is not taken for
    # a librarian. Flow 1 is its pair (a reader whose status loads) and flow 6 the other one (a
    # librarian, whose status is refused with 403 on purpose).
    book = make_book(db)
    reader = make_reader(db)
    login_page.fail_request("**/me/status", 500, "Internal Server Error")  # a plain text, not JSON

    library = login_page.open().sign_in_as(reader)

    expect_nothing_to_work_with(library, book.title)
    # Backend: the sign-in itself worked, one token for this reader.
    assert db.query(Token).filter_by(user_id=reader.id).count() == 1


def test_failed_catalog_shows_the_error_and_nothing_to_work_with(login_page: LoginPage, db: Session) -> None:
    # UI flow 8: design.md section 8 (the page shows the reason of a failure). AUTH-02, CAT-02.
    # The status loads (the reader is known), the catalog does not: the page still shows the error
    # and no status block, no buttons. Flow 1 is its pair (a reader whose catalog loads).
    book = make_book(db)
    reader = make_reader(db)
    login_page.fail_request("**/items", 500, "Internal Server Error")  # a plain text, not JSON

    library = login_page.open().sign_in_as(reader)

    expect_nothing_to_work_with(library, book.title)
    assert db.query(Token).filter_by(user_id=reader.id).count() == 1


def test_reader_signs_out_and_the_login_form_returns(login_page: LoginPage, sign_in: Callable[[User], LibraryPage], db: Session) -> None:
    # UI flow 9: design.md section 8 (sign out). AUTH-07 (after logout the token is gone).
    # Flows 1 to 8 show the page after a sign-in; this one shows it going back.
    reader = make_reader(db)
    library = sign_in(reader)

    library.sign_out()

    # The message is the last thing the page does on sign-out, so the checks below see its result.
    expect(library.message).to_have_text(LibraryPage.SIGNED_OUT)
    expect(login_page.sign_in_button).to_be_visible()
    expect(login_page.password_field).to_have_value("")  # it was filled at the sign-in
    expect(library.sign_out_button).to_be_hidden()
    expect(library.catalog_heading).to_be_hidden()
    # Backend: the logout call reached the API and removed the token (AUTH-07).
    assert db.query(Token).filter_by(user_id=reader.id).count() == 0


def test_wrong_password_is_refused_with_its_reason(login_page: LoginPage, library_page: LibraryPage, db: Session) -> None:
    # UI flow 10: design.md section 8 (errors). AUTH-03. Its pair is flow 1 (the right password).
    # The message is the API's own text for AUTH-03; the router has it as a literal, not a constant.
    invalid_login = "Invalid login or password"
    reader = make_reader(db)

    login_page.open().submit_credentials(reader.login, f"{reader.plain_password}-wrong")

    expect(library_page.message).to_have_text(invalid_login)
    # The page stays on the form: no catalog, and the form is still there to try again.
    expect(login_page.sign_in_button).to_be_visible()
    expect(library_page.catalog_heading).to_be_hidden()
    # Backend: a refused sign-in issues no token.
    assert db.query(Token).filter_by(user_id=reader.id).count() == 0

    # The same reader then signs in with the right password, on the same page. The refusal's
    # message goes away: sign_in_as waits for the page to render, so the empty message is checked
    # after the page has changed, not before it (an empty message is also true before that).
    library = login_page.sign_in_as(reader)
    expect(library.catalog_heading).to_be_visible()
    expect(library.message).to_have_text("")
    expect(login_page.sign_in_button).to_be_hidden()
    assert db.query(Token).filter_by(user_id=reader.id).count() == 1

