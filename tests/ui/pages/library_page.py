"""The page a signed-in user sees: the catalog, a reader's own loans and session, messages.

Page objects own the locators and the clicks. They never assert about the rules: what is
expected on the page stays in the test, so the test shows what it checks.

Locators: role, label or text first (what a reader sees); data-testid only for the two lists,
the session text and the application container (the refresh counter), which have no accessible
name or role of their own.
"""
import re
from contextlib import contextmanager
from typing import Iterator

from playwright.sync_api import Locator, Page, expect


class LibraryPage:
    # Texts the page itself writes (app/static/index.html). They live here so a test and the page
    # object do not each carry their own copy of the literal.
    BORROWED = "Borrowed"
    SESSION_STARTED = "Session started"
    RETURNED = "Returned"
    # Names of the buttons (accessible names, as a reader reads them).
    BORROW_BUTTON = "Borrow"
    START_SESSION_BUTTON = "Start session"
    RETURN_BUTTON = "Return"
    SIGN_OUT_BUTTON = "Sign out"
    CATALOG_HEADING = "Catalog"
    SIGNED_OUT = "Signed out"
    # What the page says when a failed answer has no readable reason (for example a plain-text 500).
    REQUEST_FAILED = "Request failed"
    # The heading of the status block, which the page shows to a reader and hides for a librarian.
    STATUS_HEADING = "My status"
    # What the session line says when the reader has no active grimoire session.
    NO_ACTIVE_SESSION = "No active session"

    def __init__(self, page: Page) -> None:
        self.page = page

    # Where things are on the page.
    @property
    def catalog(self) -> Locator:
        return self.page.get_by_test_id("catalog")

    @property
    def message(self) -> Locator:
        return self.page.get_by_role("status")

    @property
    def catalog_buttons(self) -> Locator:
        """Every button in the catalog (Borrow, Start session): a reader's actions."""
        return self.catalog.get_by_role("button")

    @property
    def catalog_heading(self) -> Locator:
        return self.page.get_by_role("heading", name=self.CATALOG_HEADING)

    @property
    def sign_out_button(self) -> Locator:
        return self.page.get_by_role("button", name=self.SIGN_OUT_BUTTON)

    @property
    def status_heading(self) -> Locator:
        """The heading of the reader's status block (hidden for a librarian)."""
        return self.page.get_by_role("heading", name=self.STATUS_HEADING)

    @property
    def loans(self) -> Locator:
        """Rows of the reader's open loans."""
        return self.page.get_by_test_id("loans").get_by_role("listitem")

    @property
    def active_session(self) -> Locator:
        return self.page.get_by_test_id("active-session")

    def catalog_item(self, title: str) -> Locator:
        """The catalog row of the item with this title (a row reads "<title> (<kind>, copies: N)")."""
        return self.catalog.get_by_role("listitem").filter(has_text=re.compile(rf"^{re.escape(title)} \("))

    @staticmethod
    def copies_text(copies: int) -> str:
        """The copy count as a catalog row writes it."""
        return f"copies: {copies}"

    def row_buttons(self, title: str) -> Locator:
        """The buttons in the catalog row of this item (not the whole catalog: other rows may exist)."""
        return self.catalog_item(title).get_by_role("button")

    def loan_of_item(self, item_id: int) -> Locator:
        """The loan row of this item (a row reads "Item <id>, due <date>")."""
        return self.loans.filter(has_text=f"Item {item_id},")

    def browser_storage_keys(self) -> list[str]:
        """Keys that the page has written to localStorage and sessionStorage.

        design.md section 8: the token stays in a JavaScript variable, never in browser storage.
        expect(...) has no matcher for storage, so the test reads the keys and compares them.
        """
        return self.page.evaluate("[...Object.keys(localStorage), ...Object.keys(sessionStorage)]")

    # What a reader can do.
    def sign_out(self) -> None:
        self.sign_out_button.click()

    def borrow_button(self, title: str) -> Locator:
        return self.catalog_item(title).get_by_role("button", name=self.BORROW_BUTTON)

    def start_session_button(self, title: str) -> Locator:
        return self.catalog_item(title).get_by_role("button", name=self.START_SESSION_BUTTON)

    def borrow(self, title: str) -> None:
        self.borrow_button(title).click()

    def start_session(self, title: str) -> None:
        self.start_session_button(title).click()

    def return_loan(self, item_id: int) -> None:
        self.loan_of_item(item_id).get_by_role("button", name=self.RETURN_BUTTON).click()

    @contextmanager
    def waiting_for_refresh(self) -> Iterator[None]:
        """Run an action and wait until the page has rendered the refresh that follows it.

        A negative check (no loan row, no text) is true before the page has rendered anything, so
        it needs a positive wait first. The page counts finished refreshes in data-refreshes
        (a test hook in index.html); the count goes up by one at the end of refresh(), after the
        page has filled the catalog and, for a reader, the loans and the session text. A librarian
        has no status, and the count goes up for a librarian too, so this wait serves both roles.
        """
        app = self.page.get_by_test_id("app")
        before = int(app.get_attribute("data-refreshes") or 0)
        yield
        expect(app).to_have_attribute("data-refreshes", str(before + 1))
