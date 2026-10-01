import itertools
import os
import tempfile
from datetime import date, datetime, time, timedelta
from pathlib import Path

# The database is chosen before the application is imported.
_db_file = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db_file}"

import pytest  # noqa: E402
import yaml  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from jsonschema import validate  # noqa: E402

from app.clock import TEST_MODE_ON_VALUE, TEST_MODE_VARIABLE  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Item, Loan, User  # noqa: E402
from app.routers.catalog import COPIES_BY_KIND  # noqa: E402
from app.security import hash_password  # noqa: E402


@pytest.fixture
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(autouse=True)
def enable_test_mode(monkeypatch):
    """Every test runs in test mode (CLK-02), because that is the only mode in which a stored
    reader clock is honoured. The few tests about the mode itself change it with use_test_mode."""
    monkeypatch.setenv(TEST_MODE_VARIABLE, TEST_MODE_ON_VALUE)


@pytest.fixture
def client(db):
    return TestClient(app)


# --- Shared test data factories ----------------------------------------------
# Centralized here so every test file builds readers, librarians and items the
# same way, instead of each file keeping its own slightly different copy.

DEFAULT_PASSWORD = "test-password"

# One arbitrary calendar day: no rule under test depends on which day it is.
TEST_DAY = date(2026, 9, 24)


def on_test_day(clock_time: time) -> datetime:
    """A moment on the fixed test day: tests state hall-local time and never build it by hand."""
    return datetime.combine(TEST_DAY, clock_time)


def at(hour: int, minute: int = 0, second: int = 0) -> datetime:
    return on_test_day(time(hour, minute, second))


def iso(moment: datetime) -> str:
    return moment.isoformat()

# An item id guaranteed not to exist, since every test starts from empty tables.
NONEXISTENT_ITEM_ID = 999999

# Same guarantee, for a user id (readers/librarians share the users table).
# Deliberately a different literal from NONEXISTENT_ITEM_ID so a test failure's
# traceback can't be misread as the two ids having been confused with each other.
NONEXISTENT_USER_ID = 999998

# Same guarantee, for a loan id. Also deliberately distinct from the two above.
NONEXISTENT_LOAN_ID = 999997

# A moment safely inside hall hours (10:00-20:00) and inside the grimoire session
# start window (10:00-17:00), shared so every test file picks the same one instead
# of each re-deriving its own "any time that works" value.
WITHIN_HALL_HOURS = on_test_day(time(11, 0, 0))
OUTSIDE_HALL_HOURS = on_test_day(time(3, 0, 0))

# The calendar-year boundary case of CC-31, stated once for every file that checks it.
# Deliberate literals: they are a calendar fact (a loan crossing 31 December), not a spec parameter.
YEAR_BOUNDARY_BORROWED_ON = date(2026, 12, 25)
YEAR_BOUNDARY_LEVEL = "archmage"
YEAR_BOUNDARY_DUE_ON = date(2027, 1, 15)

# Fixed-offset zones with no daylight saving, 26 hours apart (UTC+14 and UTC-12): tests that
# switch the library's time zone use these, so the expected difference never depends on the date.
FAR_EAST_ZONE = "Etc/GMT-14"
FAR_WEST_ZONE = "Etc/GMT+12"

_unique = itertools.count(1)


def make_reader(
    db,
    level: str = "mage",
    clock_time: datetime | None = None,
    login: str | None = None,
    password: str = DEFAULT_PASSWORD,
) -> User:
    reader = User(
        login=login or f"reader-{next(_unique)}",
        password_hash=hash_password(password),
        role="reader",
        level=level,
        clock_time=clock_time,
    )
    db.add(reader)
    db.commit()
    reader.plain_password = password  # test-only convenience, not a mapped column
    return reader


def make_librarian(
    db,
    clock_time: datetime | None = None,
    login: str | None = None,
    password: str = DEFAULT_PASSWORD,
) -> User:
    librarian = User(
        login=login or f"librarian-{next(_unique)}",
        password_hash=hash_password(password),
        role="librarian",
        level=None,
        clock_time=clock_time,
    )
    db.add(librarian)
    db.commit()
    librarian.plain_password = password
    return librarian


def make_grimoire(db) -> Item:
    grimoire = Item(title=f"Grimoire {next(_unique)}", kind="grimoire", copies=COPIES_BY_KIND["grimoire"])
    db.add(grimoire)
    db.commit()
    return grimoire


def make_book(db) -> Item:
    book = Item(title=f"Book {next(_unique)}", kind="book", copies=COPIES_BY_KIND["book"])
    db.add(book)
    db.commit()
    return book


def login(client, user: User) -> str:
    """Log in as a user created by make_reader/make_librarian and return the token."""
    response = client.post("/auth/login", json={"login": user.login, "password": user.plain_password})
    assert response.status_code == 200, response.json()
    return response.json()["token"]


def start_session(client, user: User, item_id: int):
    token = login(client, user)
    return client.post(
        "/me/sessions",
        json={"item_id": item_id},
        headers={"Authorization": f"Bearer {token}"},
    )


def borrow(client, user: User, item_id: int):
    token = login(client, user)
    return client.post(
        "/me/loans",
        json={"item_id": item_id},
        headers={"Authorization": f"Bearer {token}"},
    )


def return_loan(client, user: User, loan_id: int):
    token = login(client, user)
    return client.post(
        f"/me/loans/{loan_id}/return",
        headers={"Authorization": f"Bearer {token}"},
    )


def change_level(client, acting_user: User, reader_id: int, new_level: str):
    """Call PATCH /readers/{reader_id}/level as `acting_user` (typically a librarian)."""
    token = login(client, acting_user)
    return client.patch(
        f"/readers/{reader_id}/level",
        json={"level": new_level},
        headers={"Authorization": f"Bearer {token}"},
    )


def make_overdue_reader(client, db, level: str = "apprentice", *, clock_time=None):
    """A reader with one overdue loan (OVD-04), so the block check rejects them.

    Borrows within hall hours and backdates that loan, rather than writing `due_at`
    by hand, so the loan looks exactly like one a real borrow would have produced.
    `clock_time` (default: unchanged, still within hall hours) is set afterwards,
    so a caller can move the reader outside hall hours without the borrow itself failing.
    """
    reader = make_reader(db, level, WITHIN_HALL_HOURS)
    loan = borrow(client, reader, make_book(db).id).json()
    age_loan_past_due(db, loan["loan_id"], days_past_due=1)
    if clock_time is not None:
        reader.clock_time = clock_time
        db.commit()
    return reader


def age_loan_past_due(db, loan_id: int, *, days_past_due: int) -> None:
    """Backdate a loan so it is `days_past_due` days overdue, the same way AUTH-08
    ages a token: writing directly to the stored row rather than waiting for real time."""
    loan = db.query(Loan).filter_by(id=loan_id).one()
    loan.due_at = TEST_DAY - timedelta(days=days_past_due)
    db.commit()


def list_items(client, user: User):
    """Call GET /items as `user` (any authenticated user may)."""
    token = login(client, user)
    return client.get("/items", headers={"Authorization": f"Bearer {token}"})


def remove_item(client, acting_user: User, item_id: int):
    """Call DELETE /items/{item_id} as `acting_user` (typically a librarian)."""
    token = login(client, acting_user)
    return client.delete(f"/items/{item_id}", headers={"Authorization": f"Bearer {token}"})


def my_status(client, user: User):
    """Call GET /me/status as `user` (a reader)."""
    token = login(client, user)
    return client.get("/me/status", headers={"Authorization": f"Bearer {token}"})


def use_time_zone(monkeypatch, zone: str) -> None:
    """Run the application in the library time zone `zone` (CLK-05) for the rest of the test."""
    monkeypatch.setenv("LIBRARY_TIME_ZONE", zone)


def use_test_mode(monkeypatch, value: str | None) -> None:
    """Set the test-mode variable to `value` for the rest of the test; None removes it (CLK-02)."""
    if value is None:
        monkeypatch.delenv(TEST_MODE_VARIABLE, raising=False)
    else:
        monkeypatch.setenv(TEST_MODE_VARIABLE, value)


def set_clock(db, user: User, moment: datetime) -> None:
    """Fix `user`'s clock at `moment` (CLK-03), the way every boundary test moves a reader in time."""
    user.clock_time = moment
    db.commit()


def status_at(client, db, reader: User, moment: datetime) -> dict:
    """The reader's own status (CAT-06) as seen when their clock shows `moment`."""
    set_clock(db, reader, moment)
    response = my_status(client, reader)
    assert response.status_code == 200, response.json()
    return response.json()


def add_item(client, acting_user: User, title: str, kind: str):
    """Call POST /items as `acting_user` (typically a librarian)."""
    token = login(client, acting_user)
    return client.post(
        "/items",
        json={"title": title, "kind": kind},
        headers={"Authorization": f"Bearer {token}"},
    )


def resolve_schema_ref(contract: dict, schema: dict) -> dict:
    """Resolve a local '#/...' $ref against `contract`; jsonschema.validate can't do this itself."""
    if "$ref" in schema:
        target = contract
        for part in schema["$ref"].lstrip("#/").split("/"):
            target = target[part]
        return target
    return schema


# --- Shared OpenAPI contract access -------------------------------------------
# Loaded once here rather than in every test file, so there is exactly one place
# that knows how to find a response schema in openapi.yaml.

CONTRACT = yaml.safe_load((Path(__file__).parent.parent / "openapi.yaml").read_text())


def schema_for(path: str, method: str, status_code: int) -> dict:
    """The (ref-resolved) response schema for `path`/`method`/`status_code` in the contract."""
    responses = CONTRACT["paths"][path][method]["responses"]
    schema = responses[str(status_code)]["content"]["application/json"]["schema"]
    return resolve_schema_ref(CONTRACT, schema)


def schema_getter(path: str, method: str):
    """`schema_getter("/me/loans", "post")(409)` is the response schema of that operation and status."""

    def schema_of(status_code: int) -> dict:
        return schema_for(path, method, status_code)

    return schema_of


def rejection_asserter(path: str, model, *, method: str = "post"):
    """The rejection check of one creating endpoint: status code, contract-shaped body, the reason
    in the message (LOAN-10), and - because a rejection must create nothing - the number of
    stored `model` rows, which `existing` states (rows the test itself created beforehand)."""

    def assert_rejected(response, status_code: int, db, expected_fragment: str | None = None, *, existing: int = 0) -> None:
        assert_error_response(response, status_code, path, method, expected_fragment=expected_fragment)
        assert db.query(model).count() == existing

    return assert_rejected


def assert_error_response(
    response, status_code: int, path: str, method: str, *, expected_fragment: str | None = None
) -> dict:
    """Common shape of every rejection: the status code, a body matching the contract,
    and - when given - the message stating the reason (LOAN-10). Returns the body so
    callers can add their own checks (e.g. that nothing was persisted)."""
    assert response.status_code == status_code
    body = response.json()
    validate(body, schema_for(path, method, status_code))
    assert "detail" in body
    if expected_fragment is not None:
        assert expected_fragment in body["detail"]
    return body


def assert_validation_error(response, path: str, method: str = "post", *, field: str | None = None) -> None:
    """A 422 whose body matches the contract and lists at least one field error.

    When `field` is given, that field must be the one the error points at, so the test proves
    the request was refused for the reason it names and not for some unrelated one."""
    assert response.status_code == 422
    body = response.json()
    validate(body, schema_for(path, method, 422))
    assert body["detail"]  # non-empty list of field errors
    if field is not None:
        assert any(error["loc"][-1] == field for error in body["detail"]), body["detail"]
