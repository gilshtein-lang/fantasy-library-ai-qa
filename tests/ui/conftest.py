import threading
import time

import pytest
import uvicorn

from app.main import app
from tests.ui.pages.login_page import LoginPage

SERVER_START_TIMEOUT_SECONDS = 10


@pytest.fixture(scope="session")
def base_url():
    """The real application on a free local port, in the same process as the tests.

    Same process means the same temporary database and the same environment as every other
    test (the autouse test-mode fixture and the `db` fixture work unchanged). pytest-playwright
    resolves page.goto("/") against this fixture.
    """
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + SERVER_START_TIMEOUT_SECONDS
    while not server.started:  # start-up only; tests themselves never sleep to wait for state
        assert thread.is_alive() and time.monotonic() < deadline, "the test server did not start"
        time.sleep(0.05)
    port = server.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=SERVER_START_TIMEOUT_SECONDS)


@pytest.fixture
def login_page(page) -> LoginPage:
    """The login page object on the browser page that pytest-playwright provides."""
    return LoginPage(page)
