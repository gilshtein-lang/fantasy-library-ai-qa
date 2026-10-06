"""The login form (the page at "/" before a reader signs in)."""
from playwright.sync_api import Page, expect

from tests.ui.pages.library_page import LibraryPage


class LoginPage:
    def __init__(self, page: Page) -> None:
        self.page = page

    def open(self) -> "LoginPage":
        self.page.goto("/")
        return self

    def sign_in_as(self, user) -> LibraryPage:
        """Fill the form with the user's credentials and wait until the catalog is shown.

        The wait is the only check here: it makes sure the next step starts on the library page.
        """
        self.page.get_by_test_id("login").fill(user.login)
        self.page.get_by_test_id("password").fill(user.plain_password)
        self.page.get_by_test_id("sign-in").click()
        library = LibraryPage(self.page)
        expect(library.catalog).to_be_visible()
        return library
