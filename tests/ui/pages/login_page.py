"""The login form (the page at "/" before a reader signs in)."""
from playwright.sync_api import Page, expect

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
        """Fill the form with the user's credentials and wait until the page has loaded the status.

        The wait is the only check here. The page fills the catalog, then the loans, then the session
        text (refresh() in index.html), so a non-empty session text means the status has been
        rendered. The catalog is not used for this: an empty list has no size, so it is not
        "visible" and the wait would time out for a reader with an empty catalog.

        This wait fits a reader only. For a librarian the page shows no status, the session text
        stays empty and the wait times out (checked in a scratch probe); a flow for the librarian's
        view needs another wait.
        """
        self.page.get_by_label("Login", exact=True).fill(user.login)
        self.page.get_by_label("Password", exact=True).fill(user.plain_password)
        self.page.get_by_role("button", name=self.SIGN_IN_BUTTON).click()
        library = LibraryPage(self.page)
        expect(library.active_session).not_to_be_empty()
        return library
