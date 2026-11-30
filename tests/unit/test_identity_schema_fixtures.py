"""Spec 02 task 2.1: the canonical schema accepts the valid fixtures and rejects the invalid ones
at the expected JSON path."""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from app.identity.schema import SCHEMA_PATH, load_schema, schema_version

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "identity"
VALID = sorted((FIXTURES / "valid").glob("*.json"))
INVALID = sorted(p for p in (FIXTURES / "invalid").glob("*.json") if p.stem != "expected-paths")
EXPECTED = json.loads((FIXTURES / "invalid" / "expected-paths.json").read_text(encoding="utf-8"))


def validator() -> Draft202012Validator:
    return Draft202012Validator(load_schema(), format_checker=FormatChecker())


def test_schema_is_itself_valid_and_versioned():
    Draft202012Validator.check_schema(load_schema())
    assert SCHEMA_PATH.is_file()
    assert schema_version() == "1.0"


def test_fixture_counts_match_the_spec():
    assert len(VALID) == 6
    assert len(INVALID) == 8


@pytest.mark.parametrize("path", VALID, ids=lambda p: p.stem)
def test_valid_fixture_passes(path: Path):
    errors = list(validator().iter_errors(json.loads(path.read_text(encoding="utf-8"))))
    assert errors == []


@pytest.mark.parametrize("path", INVALID, ids=lambda p: p.stem)
def test_invalid_fixture_fails_at_the_expected_path(path: Path):
    errors = list(validator().iter_errors(json.loads(path.read_text(encoding="utf-8"))))
    assert errors, "fixture should be rejected"
    paths = {
        "/" + "/".join(str(p) for p in e.absolute_path) if e.absolute_path else "" for e in errors
    }
    assert EXPECTED[path.stem] in paths
