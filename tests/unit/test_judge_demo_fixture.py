"""The public judge walkthrough (apps/web/src/copy/judge-demo.generated.json) is generated from the
seeded synthetic replies and the real reconciliation engine. These tests keep it current and keep it
free of anything private."""

import json
import sys
from pathlib import Path

import pytest

DEMO = Path(__file__).resolve().parents[2] / "tools" / "demo"
sys.path.insert(0, str(DEMO))

import export_judge_demo as export  # noqa: E402
import judge_replies  # noqa: E402
import people  # noqa: E402

FIXTURE = export.OUT


@pytest.fixture(scope="module")
def committed():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_committed_file_equals_a_fresh_export(committed):
    assert committed == export.build(), "run tools/demo/export_judge_demo.py and commit the result"


def test_the_replay_finds_all_four_kinds_like_the_live_seed(committed):
    s = committed["summary"]
    assert (s["agreement"], s["variation"], s["contradiction"], s["unique"]) == (4, 1, 1, 3)
    assert (s["decided"], s["deferred"]) == (8, 1)  # the same counts the seeded stack reports


def test_every_group_has_a_decision_that_matches_the_seed_rule(committed):
    for g in committed["groups"]:
        labels = {c["label"] for c in g["claims"]}
        action, _, _ = judge_replies.decision_for(g["kind"], labels)
        assert g["decision"]["action"] == action
        if action == "defer":
            assert g["outcome"] == "undecided" and g["decision"]["added"] == []


def test_the_rejected_inference_is_shown_as_rejected_and_never_reconciled(committed):
    rows = [r for s in committed["sources"] for r in s["rows"]]
    rejected = [r for r in rows if r["review"]["status"] == "rejected"]
    assert [r["label"] for r in rejected] == ["Perfectionist"]
    assert all(c["label"] != "Perfectionist" for g in committed["groups"] for c in g["claims"])


def test_everything_in_it_is_synthetic_and_marked_so(committed):
    assert committed["synthetic"] is True
    assert {s["provider"] for s in committed["sources"]} == {"chatgpt", "claude"}
    for source in committed["sources"]:
        for r in source["rows"]:
            assert r["evidence"].startswith("Synthetic demo evidence")
    for g in committed["groups"]:
        assert all(c["evidence"].startswith("Synthetic demo evidence") for c in g["claims"])


def test_no_community_private_statement_or_email_is_in_it(committed):
    text = json.dumps(committed).lower()
    for p in people.ALL_PEOPLE:
        assert p["email"].lower() not in text
        for _category, label, value, public in p["statements"]:
            if not public:
                assert label.lower() not in text and value.lower() not in text, label
    assert "demo.untold.example" not in text
    assert "@" not in text  # no email-like string at all


def test_circles_only_name_demo_people_and_match_the_seed(committed):
    handles = {p["handle"] for p in people.ALL_PEOPLE}
    assert len(committed["circles"]) == len(people.CIRCLES)
    for c in committed["circles"]:
        assert {c["owner"], *c["members"], *c["pending"]} <= handles


def test_check_mode_reports_a_stale_file(tmp_path, monkeypatch, capsys):
    stale = tmp_path / "stale.json"
    stale.write_text('{"summary": {}}', encoding="utf-8")
    monkeypatch.setattr(export, "OUT", stale)
    monkeypatch.setattr(sys, "argv", ["export_judge_demo.py", "--check"])
    assert export.main() == 1
    assert "out of date" in capsys.readouterr().out
