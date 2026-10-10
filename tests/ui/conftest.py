import threading
from typing import Callable, Iterator

import pytest
import uvicorn
from playwright.sync_api import ConsoleMessage, Page

from app.main import app
from app.models import User
from tests.ui.pages.library_page import LibraryPage
from tests.ui.pages.login_page import LoginPage

SERVER_START_TIMEOUT_SECONDS = 10

# Playwright waits 30 s by default for a click, a fill or a page load before it fails. The page here
# answers in milliseconds, so a missing element is a defect that should fail fast. expect(...) waits
# 5 s by default; the same limit is set for the actions.
ACTION_TIMEOUT_MS = 5000

# Chromium logs every 4xx/5xx answer of a fetch as a console error with this text. The page turns a
# refusal into a message that the flows check, so a refusal is not a page error.
RESOURCE_FAILURE_PREFIX = "Failed to load resource"


class _Server(uvicorn.Server):
    """A uvicorn server that reports when it has started, so no test or fixture has to poll."""

    def __init__(self, config: uvicorn.Config) -> None:
        super().__init__(config)
        self.ready = threading.Event()

    async def startup(self, sockets=None) -> None:
        await super().startup(sockets=sockets)
        self.ready.set()


@pytest.fixture(scope="session")
def base_url() -> Iterator[str]:
    """The real application on a free local port, in the same process as the tests.

    Same process means the same temporary database and the same environment as every other
    test (the autouse test-mode fixture and the `db` fixture work unchanged). pytest-playwright
    resolves page.goto("/") against this fixture.
    """
    server = _Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    assert server.ready.wait(SERVER_START_TIMEOUT_SECONDS), "the test server did not start"
    port = server.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=SERVER_START_TIMEOUT_SECONDS)


@pytest.fixture(autouse=True)
def no_page_errors(page: Page) -> Iterator[None]:
    """Fail the test on an uncaught error in the page or an error written to the browser console.

    Without it a script that throws after the page has rendered leaves every flow green.
    """
    errors: list[str] = []

    def on_console(message: ConsoleMessage) -> None:
        if message.type == "error" and not message.text.startswith(RESOURCE_FAILURE_PREFIX):
            errors.append(f"console error: {message.text}")

    page.on("pageerror", lambda error: errors.append(f"uncaught error: {error}"))
    page.on("console", on_console)
    yield
    page.evaluate("0")  # any call to the browser delivers the events that are still waiting
    assert not errors, "the page reported errors:\n" + "\n".join(errors)


@pytest.fixture
def login_page(page: Page) -> LoginPage:
    """The login page object on the browser page that pytest-playwright provides."""
    return LoginPage(page)


@pytest.fixture
def library_page(page: Page) -> LibraryPage:
    """The library page object on the same browser page, for a flow that never signs in."""
    return LibraryPage(page)


@pytest.fixture
def sign_in(login_page: LoginPage) -> Callable[[User], LibraryPage]:
    """Sign a user in through the login form and return the library page.

    The page keeps the token in memory only (design.md section 8), so a browser storage state
    cannot carry a session from one test to the next: every flow signs in through the form.
    """

    def _sign_in(user: User) -> LibraryPage:
        return login_page.open().sign_in_as(user)

    return _sign_in


@pytest.fixture(autouse=True)
def short_action_timeout(page: Page) -> None:
    page.set_default_timeout(ACTION_TIMEOUT_MS)
