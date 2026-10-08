"""The login form (the page at "/" before a user signs in)."""
from playwright.sync_api import Page

from app.models import User
from tests.ui.pages.library_page import LibraryPage


class LoginPage:
    SIGN_IN_BUTTON = "Sign in"  # the name of the form's button, as a reader reads it

    def __init__(self, page: Page) -> None:
        self.page = page

    def open(self) -> "LoginPage":
        self.page.goto("/")
        return self

    def sign_in_as(self, user: User) -> LibraryPage:
        """Fill the form with the user's credentials and wait until the page has rendered.

        The wait is the only check here. It is the page's refresh counter (see
        LibraryPage.waiting_for_refresh): it goes up after the page has filled the catalog and,
        for a reader, the loans and the session text. A librarian has no status and the counter
        goes up for a librarian too, so one wait serves both roles. The catalog is not used for
        this: an empty list has no size, so it is not "visible" and the wait would time out for a
        reader with an empty catalog.
        """
        self.page.get_by_label("Login", exact=True).fill(user.login)
        self.page.get_by_label("Password", exact=True).fill(user.plain_password)
        library = LibraryPage(self.page)
        with library.waiting_for_refresh():
            self.page.get_by_role("button", name=self.SIGN_IN_BUTTON).click()
        return library
