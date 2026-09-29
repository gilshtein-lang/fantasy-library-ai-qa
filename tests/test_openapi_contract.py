"""openapi.yaml is a single document; validating it once is enough.

Was duplicated verbatim in test_login.py, test_loans.py and test_start_session.py.
"""

from app.main import app
from openapi_spec_validator import validate as validate_openapi

from .conftest import CONTRACT


def test_contract_is_valid_openapi():
    validate_openapi(CONTRACT)


# --- CC-05, LOAN-09: the contract is the complete and only set of routes ------


def _routes_by_path(spec: dict) -> dict[str, set[str]]:
    """{path: {http methods}}, for comparing two OpenAPI documents' route sets."""
    return {path: {m for m in methods if m in ("get", "post", "patch", "delete")} for path, methods in spec["paths"].items()}


def test_every_route_in_the_app_matches_the_contract():
    """A route search that greps for one requirement's own path segment (e.g. "loans")
    misses a route named something else entirely, such as a hypothetical /me/finish.
    Comparing the full sets catches an undocumented or an accidentally extra route,
    for any requirement, not only the one under test at the time."""
    assert _routes_by_path(app.openapi()) == _routes_by_path(CONTRACT)


def test_no_route_suggests_renewing_or_extending_a_loan():  # LOAN-09
    suspect_words = ("renew", "extend", "prolong")

    for path in CONTRACT["paths"]:
        assert not any(word in path.lower() for word in suspect_words), path
