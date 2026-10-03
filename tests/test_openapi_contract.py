"""openapi.yaml validation and contract coverage tests."""

from openapi_spec_validator import validate as validate_openapi
import pytest

from app.main import app
from .conftest import CONTRACT


def _routes_by_path(spec: dict) -> dict[str, set[str]]:
    """{path: {http methods}}, for comparing two OpenAPI documents' route sets."""
    return {
        path: {m for m in methods if m in ("get", "post", "patch", "delete")}
        for path, methods in spec["paths"].items()
    }


# --- 1. CONTRACT VALIDATION & ROUTE MATCHING (CC-05) --------------------------

def test_contract_validation_and_route_completeness():
    """Validates OpenAPI spec syntax and ensures FastAPI routes exactly match the contract."""
    validate_openapi(CONTRACT)
    assert _routes_by_path(app.openapi()) == _routes_by_path(CONTRACT)


# --- 2. NO RENEWAL / EXTENSION ROUTES (LOAN-09) -------------------------------

@pytest.mark.parametrize("suspect_word", ["renew", "extend", "prolong"])
def test_no_route_suggests_renewing_or_extending_a_loan(suspect_word):
    """Ensures no endpoints exist for extending/renewing loans."""
    for path in CONTRACT["paths"]:
        assert suspect_word not in path.lower(), f"Forbidden keyword '{suspect_word}' found in path: {path}"