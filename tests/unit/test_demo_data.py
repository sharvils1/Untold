"""The demo world is data (tools/demo). These tests keep it honest and safe to seed."""

import sys
from pathlib import Path

import pytest

DEMO = Path(__file__).resolve().parents[2] / "tools" / "demo"
sys.path.insert(0, str(DEMO))

import judge_replies  # noqa: E402
import people  # noqa: E402
import seed  # noqa: E402

from app.identity.sensitive import sensitive_category  # noqa: E402
from app.identity.validation import validate_document  # noqa: E402
from app.profiles.handles import HANDLE_PATTERN  # noqa: E402
from app.profiles.interests import INTEREST_IDS  # noqa: E402


def test_community_size_and_unique_identities():
    everyone = people.ALL_PEOPLE
    assert 15 <= len(everyone) <= 20
    for field in ("key", "email", "handle", "name"):
        values = [p[field] for p in everyone]
        assert len(values) == len(set(values)), field
    assert all(p["email"].endswith("@demo.untold.example") for p in everyone)
    assert all(HANDLE_PATTERN.match(p["handle"]) for p in everyone)


def test_every_person_is_marked_fictional_and_has_a_private_statement():
    for p in people.ALL_PEOPLE:
        assert p["intro"].startswith("Demo account."), p["key"]
    legacy = {
        "oren",
        "juniper",
    }  # original accounts, already seeded in production, left as they are
    for p in people.PEOPLE:
        if p["key"] not in legacy:
            assert any(not s[3] for s in p["statements"]), p["key"]
        assert sum(1 for s in p["statements"] if s[3]) >= 3, p["key"]
    assert not any(not s[3] for s in people.JUDGE["statements"])  # judge privacy comes from replies


def test_interests_are_known_and_statements_not_sensitive():
    for p in people.ALL_PEOPLE:
        assert set(p["interests"]) <= INTEREST_IDS, p["key"]
        for _category, label, value, _public in p["statements"]:
            assert not sensitive_category(label, value), (p["key"], label)
        assert len(p["intro"]) <= 280


def test_presentations_are_varied():
    seen = {
        p["avatar"].get("gender_presentation", "no_preference")
        for p in people.ALL_PEOPLE
        if p["avatar"]
    }
    assert {"masculine", "feminine", "androgynous", "no_preference"} <= seen


def test_graph_refers_only_to_known_people_and_respects_rate_limits():
    keys = set(people.KEYS)
    for a, b in people.FOLLOWS:
        assert a in keys and b in keys and a != b
    for a, b, outcome in people.CONNECTIONS:
        assert a in keys and b in keys and a != b and outcome in ("accepted", "pending")
    assert len(set(people.FOLLOWS)) == len(people.FOLLOWS)
    for k in keys:
        assert sum(1 for a, _ in people.FOLLOWS if a == k) <= 30  # follow: 30 an hour
        assert sum(1 for a, _, _ in people.CONNECTIONS if a == k) <= 10  # connect: 10 an hour
        circles_joined = sum(
            1 for c in people.CIRCLES for m in (*c["members"], *c["pending"]) if m == k
        )
        assert circles_joined <= 20
        assert sum(1 for c in people.CIRCLES if c["owner"] == k) <= 3  # circle_create: 3 an hour
    for c in people.CIRCLES:
        assert {c["owner"], *c["members"], *c["pending"]} <= keys
        assert c["owner"] not in c["members"]
        assert not set(c["members"]) & set(c["pending"])
        assert not sensitive_category(c["name"], c["description"])


@pytest.mark.parametrize("provider", ["chatgpt", "claude"])
def test_synthetic_replies_validate_and_are_marked(provider):
    doc = judge_replies.reply(provider, "11111111-1111-4111-8111-111111111111")
    result = validate_document(doc)
    assert not getattr(result, "errors", None)
    for attr in doc["attributes"]:
        assert all(e["text"].startswith("Synthetic demo evidence") for e in attr["evidence"])
    assert len(doc["attributes"]) >= 7


def test_the_two_replies_overlap_and_differ():
    a = {r[2] for r in judge_replies.CHATGPT}
    b = {r[2] for r in judge_replies.CLAUDE}
    assert len(a & b) >= 4  # shared labels, so there is agreement or variation to find
    assert "Planner" in a and "Improviser" in b  # the contradiction
    assert judge_replies.PUBLIC_LABELS - a - b - {judge_replies.EDITED_CONTRADICTION[0]} == set()


def test_local_password_can_never_reach_a_hosted_project():
    local = seed.LOCAL_PASSWORD
    hosted = "https://proj.supabase.co"
    seed.check_password(local, "http://127.0.0.1:54421", True)  # local stack: fine
    with pytest.raises(SystemExit):
        seed.check_password(local, hosted, False)  # published password on a hosted URL
    with pytest.raises(SystemExit):
        seed.check_password("x" * 20, hosted, True)  # --local aimed at a hosted URL
    with pytest.raises(SystemExit):
        seed.check_password("short-one", hosted, False)  # too short for a hosted project
    seed.check_password("a-long-private-password-1", hosted, False)


def test_reset_can_only_delete_demo_accounts():
    class Fake(seed.Seed):
        def __init__(self):
            self.calls = []
            self.local = True

        def call(self, token, method, path, **kw):
            self.calls.append(path)

    fake = Fake()
    fake.delete_account("t", people.KEYS["mira"])
    assert fake.calls == ["/api/account/delete"]
    outsider = {"key": "mira", "email": "someone@example.com"}
    with pytest.raises(seed.DemoSafetyError):
        fake.delete_account("t", outsider)
    with pytest.raises(seed.DemoSafetyError):
        fake.delete_account("t", {"key": "nobody", "email": "x@demo.untold.example"})


def test_seed_never_writes_the_database_directly():
    source = (DEMO / "seed.py").read_text(encoding="utf-8")
    assert "psycopg" not in source and "DATABASE_URL" not in source
