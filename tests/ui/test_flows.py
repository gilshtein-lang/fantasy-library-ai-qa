"""End-to-end UI flows (DEC-32): a real browser against the real application.

Only the few key flows live here. Rules and boundaries are checked at the API level and are
not repeated through the page. Setup (readers, items, clocks) goes straight to the database
(DEC-59); the page is used only for what the test is about.
"""
from playwright.sync_api import Page, expect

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


def sign_in(page: Page, reader) -> None:
    page.goto("/")
    page.get_by_test_id("login").fill(reader.login)
    page.get_by_test_id("password").fill(reader.plain_password)
    page.get_by_test_id("sign-in").click()
    expect(page.get_by_test_id("catalog")).to_be_visible()


def test_reader_signs_in_and_sees_the_catalog(page, db):
    # UI flow 1: login, catalog.
    book = make_book(db)
    reader = make_reader(db)

    sign_in(page, reader)

    expect(page.get_by_test_id(f"item-{book.id}")).to_contain_text(book.title)
    expect(page.get_by_test_id("loans").locator("li")).to_have_count(0)


def test_reader_borrows_a_book(page, db):
    # UI flow 2: borrowing; the due date comes from the loan-term rule for the reader's level.
    book = make_book(db)
    reader = make_reader(db, level="mage", clock_time=WITHIN_HALL_HOURS)

    sign_in(page, reader)
    page.get_by_test_id(f"borrow-{book.id}").click()

    loans = page.get_by_test_id("loans").locator("li")
    expect(loans).to_have_count(1)
    expect(loans.first).to_contain_text(due_date(WITHIN_HALL_HOURS, "mage").isoformat())


def test_rejection_reason_is_shown_on_the_page(page, db):
    # UI flow 3: LOAN-10, LOAN-11. The reader sees the reason, and no loan appears.
    book = make_book(db)
    reader = make_reader(db, clock_time=OUTSIDE_HALL_HOURS)

    sign_in(page, reader)
    page.get_by_test_id(f"borrow-{book.id}").click()

    expect(page.get_by_test_id("message")).to_have_text(hours_rejection(OUTSIDE_HALL_HOURS))
    expect(page.get_by_test_id("loans").locator("li")).to_have_count(0)


def test_mage_starts_a_grimoire_session(page, db):
    # UI flow 4: the session end comes from the session-length rule.
    grimoire = make_grimoire(db)
    reader = make_reader(db, level="mage", clock_time=WITHIN_HALL_HOURS)

    sign_in(page, reader)
    page.get_by_test_id(f"start-session-{grimoire.id}").click()

    expect(page.get_by_test_id("active-session")).to_contain_text(session_end(WITHIN_HALL_HOURS).isoformat())


def test_reader_returns_a_book(page, client, db):
    # UI flow 5: the loan is created through the API helper, the return through the page.
    book = make_book(db)
    reader = make_reader(db, level="mage", clock_time=WITHIN_HALL_HOURS)
    loan_id = borrow(client, reader, book.id).json()["loan_id"]

    sign_in(page, reader)
    expect(page.get_by_test_id(f"loan-{loan_id}")).to_be_visible()
    page.get_by_test_id(f"return-{loan_id}").click()

    expect(page.get_by_test_id("loans").locator("li")).to_have_count(0)
