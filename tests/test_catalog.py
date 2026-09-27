import pytest
from jsonschema import validate

from .conftest import add_item, assert_error_response, make_librarian, make_reader, schema_for

ITEMS_PATH = "/items"


def schema_of(status_code: int) -> dict:
    return schema_for(ITEMS_PATH, "post", status_code)


@pytest.mark.parametrize(
    ("kind", "expected_copies"),
    [
        ("book", 2),  # CAT-05
        ("grimoire", 1),  # CAT-05
    ],
)
def test_librarian_adds_an_item(client, db, kind, expected_copies):  # CAT-01, CAT-03
    librarian = make_librarian(db)

    response = add_item(client, librarian, f"Test {kind}", kind)

    assert response.status_code == 201
    validate(response.json(), schema_of(201))
    body = response.json()
    assert body["kind"] == kind
    assert body["copies"] == expected_copies


def test_reader_cannot_add_an_item(client, db):  # CC-42, CAT-03, AUTH-05
    reader = make_reader(db, "mage")

    response = add_item(client, reader, "Forbidden Tome", "book")

    assert_error_response(response, 403, ITEMS_PATH, "post", expected_fragment="librarian")
