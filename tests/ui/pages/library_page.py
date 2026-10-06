"""The page a signed-in reader sees: catalog, own loans, own session, messages.

Page objects own the selectors and the clicks. They never assert about the rules: what is
expected on the page stays in the test, so the test shows what it checks.
"""
from playwright.sync_api import Locator, Page


class LibraryPage:
    def __init__(self, page: Page) -> None:
        self.page = page

    # Where things are on the page.
    @property
    def catalog(self) -> Locator:
        return self.page.get_by_test_id("catalog")

    @property
    def message(self) -> Locator:
        return self.page.get_by_test_id("message")

    @property
    def loans(self) -> Locator:
        """Rows of the reader's open loans."""
        return self.page.get_by_test_id("loans").locator("li")

    @property
    def active_session(self) -> Locator:
        return self.page.get_by_test_id("active-session")

    def catalog_item(self, item_id: int) -> Locator:
        return self.page.get_by_test_id(f"item-{item_id}")

    def loan(self, loan_id: int) -> Locator:
        return self.page.get_by_test_id(f"loan-{loan_id}")

    # What a reader can do.
    def borrow(self, item_id: int) -> None:
        self.page.get_by_test_id(f"borrow-{item_id}").click()

    def start_session(self, item_id: int) -> None:
        self.page.get_by_test_id(f"start-session-{item_id}").click()

    def return_loan(self, loan_id: int) -> None:
        self.page.get_by_test_id(f"return-{loan_id}").click()
