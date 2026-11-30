"""Parser, credential detection, sensitive filter, validation messages, classification."""

import json
import uuid

import pytest
from extractionutil import FIXTURES, attribute, document, evidence

from app.extraction.imports import chunk_status
from app.extraction.parser import ParseError, extract_json
from app.identity.sensitive import sensitive_category
from app.identity.validation import classify_basis, depth, validate_document
from app.privacy.secrets import contains_secret, document_contains_secret

EID = uuid.uuid4()


# ---- parser ----------------------------------------------------------------------------------
def test_parser_reads_plain_fenced_and_prose_wrapped_json():
    doc = document(EID)
    raw = json.dumps(doc)
    assert extract_json(raw) == doc
    assert extract_json(f"```json\n{raw}\n```") == doc
    assert extract_json(f"```\n{raw}\n```") == doc
    assert extract_json(f"Sure!\n{raw}\nAnything else? {{not json}}") == doc


def test_an_unmatched_brace_in_the_prose_does_not_hide_the_document():
    # Found by the property test: a lone "{" before the JSON used to swallow it.
    doc = document(EID)
    assert extract_json("Note: { this is unmatched\n" + json.dumps(doc)) == doc
    assert extract_json(json.dumps(doc) + "\n and a stray } or {") == doc


def test_a_truncated_document_is_not_mistaken_for_a_smaller_one():
    raw = json.dumps(document(EID), indent=2)
    result = extract_json(raw[: len(raw) // 2])
    assert isinstance(result, ParseError) and result.code == "invalid_json"


def test_parser_prefers_the_object_that_looks_like_an_identity_document():
    doc = document(EID)
    text = f'First an example: {{"hello": 1}}\n```json\n{json.dumps(doc)}\n```'
    assert extract_json(text) == doc


def test_parser_handles_braces_inside_strings():
    doc = document(EID, attributes=[attribute(value='Likes { and } in strings and \\" quotes.')])
    assert extract_json("noise " + json.dumps(doc) + " noise") == doc


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("", "empty"),
        ("hello", "no_json_found"),
        ("{", "invalid_json"),
        ('{"a": 1,}', "invalid_json"),
        ("[1]", "not_an_object"),
        ('"text"', "not_an_object"),
    ],
)
def test_parser_errors(text, code):
    result = extract_json(text)
    assert isinstance(result, ParseError) and result.code == code and result.message


def test_parser_does_not_repair_trailing_commas():
    assert isinstance(
        extract_json((FIXTURES / "text" / "trailing-comma.txt").read_text()), ParseError
    )


# ---- credentials -----------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text",
    [
        "sk-proj-abcdefghijklmnopqrstuvwx",
        "ghp_abcdefghijklmnopqrstuvwxyz0123",
        "xoxb-1234567890-abcdefghij",
        "Authorization: Bearer abcdefghijklmnopqrstuvwxyz123456",
        '"api_key": "abcdef123456"',
        "secret=abcdefgh",
        "AIza" + "a" * 35,
        "https://admin:s3cretpw@host.example/db",
    ],
)
def test_credentials_are_detected(text):
    assert contains_secret(text)


@pytest.mark.parametrize(
    "text",
    [
        "I like sk-learn and password managers.",
        "Keeps secrets well",
        "Enjoys token economy board games",
        "The key to my approach is patience",
        "https://example.com/path",
        "email me at ada@example.com",
    ],
)
def test_ordinary_text_is_not_flagged(text):
    assert not contains_secret(text)


def test_secret_in_any_nested_string_or_key_is_found():
    assert document_contains_secret({"a": [{"b": ["x", "sk-" + "a1B2c3D4e5F6g7H8i9J0k1L2"]}]})
    assert document_contains_secret({"sk-" + "a1B2c3D4e5F6g7H8i9J0k1L2": 1})
    assert not document_contains_secret({"a": [1, 2, {"b": "fine"}]})


# ---- sensitive categories --------------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("Was diagnosed with something", "health"),
        ("Lives with depression", "health"),
        ("Identifies as a lesbian", "sexual_orientation"),
        ("Devout Christian", "religion"),
        ("Goes to the mosque", "religion"),
        ("Registered Democrat", "political_affiliation"),
        ("Hispanic heritage", "ethnicity"),
        ("On a work visa", "immigration_status"),
        ("Lives at 12 Elm Street", "precise_location"),
        ("Her home address is private", "precise_location"),
    ],
)
def test_sensitive_text_is_caught(text, category):
    assert sensitive_category(text) == category


@pytest.mark.parametrize(
    "text",
    [
        "Folklore and fairy tales",
        "Long-distance running",
        "Writes in the morning",
        "Loves Tokyo food",
    ],
)
def test_ordinary_text_passes_the_sensitive_filter(text):
    assert sensitive_category(text) is None


# ---- validation messages ---------------------------------------------------------------------
def messages(doc):
    return {i.path: i.message for i in validate_document(doc)}


def test_valid_document_has_no_issues():
    assert validate_document(document(EID)) == []


def test_messages_are_plain_and_carry_json_paths():
    doc = document(EID)
    doc["attributes"][0]["confidence"] = 2
    doc["attributes"][0]["label"] = "x" * 81
    doc["attributes"][0]["category"] = "nope"
    doc["extra"] = 1
    got = messages(doc)
    assert got["/attributes/0/confidence"] == "must be at most 1"
    assert got["/attributes/0/label"] == "must be at most 80 characters"
    assert got["/attributes/0/category"].startswith("must be one of: interest")
    assert got[""] == "has a field that is not part of the format"


def test_missing_required_fields_are_named_without_values():
    doc = document(EID)
    del doc["attributes"][0]["evidence"]
    assert messages(doc) == {"/attributes/0": "is missing `evidence`"}


def test_a_non_object_document_is_rejected():
    assert validate_document([]) == [validate_document([])[0]]
    assert validate_document("x")[0].message == "must be a JSON object"


def test_issue_list_is_capped():
    doc = document(EID, attributes=[attribute(f"a-{i}", confidence=5) for i in range(60)])
    assert len(validate_document(doc)) == 20


def test_evidence_must_come_from_the_responding_provider():
    doc = document(EID, "claude", [attribute(evidence=[evidence("gemini")])])
    assert "/attributes/0/evidence/0/provider" in messages(doc)


def test_depth_counts_nesting_iteratively():
    assert depth({"a": {"b": [1, {"c": 1}]}}) == 4
    assert depth(json.loads('{"a":' * 500 + "1" + "}" * 500)) > 8


# ---- classification --------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("kinds", "basis"),
    [
        (["quote"], "explicit"),
        (["observation"], "explicit"),
        (["quote", "observation"], "explicit"),
        (["inference"], "inferred"),
        (["inference", "inference"], "inferred"),
        (["quote", "inference"], "mixed"),
        (["observation", "inference", "quote"], "mixed"),
    ],
)
def test_basis_classification(kinds, basis):
    assert classify_basis([evidence("claude", k) for k in kinds]) == basis


# ---- chunk status ----------------------------------------------------------------------------
def test_chunk_status_reports_missing_and_completion():
    s = chunk_status(EID, "claude", 3, [3, 1])
    assert (s.received, s.missing, s.complete) == ([1, 3], [2], False)
    assert chunk_status(EID, "claude", 3, [2, 1, 3, 3]).complete
