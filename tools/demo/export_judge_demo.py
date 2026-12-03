"""Export the public judge walkthrough: the guest's two SYNTHETIC source replies, the review
decisions, and the real reconciliation engine's groups, as one JSON file the web app renders.

Nothing here reads a database or an account. The inputs are the same fictional data the demo seed
imports (tools/demo/judge_replies.py), the engine is the one the API runs
(services/api/app/reconciliation/engine.py, a pure function), and the decisions come from the same
rule the seed uses (`decision_for`). The output is committed so the public judge pages need no
login and no private data. A test fails if the committed file drifts from what this script makes.

    cd services/api
    uv run python ../../tools/demo/export_judge_demo.py            # write the file
    uv run python ../../tools/demo/export_judge_demo.py --check    # exit 1 if it is out of date
"""

import argparse
import json
import sys
from pathlib import Path

from judge_replies import (
    PROVIDER_NAME,
    PUBLIC_LABELS,
    REVIEW,
    ROWS,
    SYNTH,
    decision_for,
)
from people import CIRCLES, KEYS

# The API package is a sibling of tools/: make `app` importable when run as a script.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "services" / "api"))

from app.identity.validation import classify_basis  # noqa: E402
from app.reconciliation import service as reconciliation_service  # noqa: E402
from app.reconciliation.engine import Observation, reconcile  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "apps/web/src/copy/judge-demo.generated.json"
PROVIDERS = ("chatgpt", "claude")
KINDS = ("contradiction", "variation", "agreement", "unique")


def _review(provider: str, label: str, value: str) -> dict:
    plan = REVIEW[provider]
    if label in plan["reject"]:
        return {"status": "rejected", "label": label, "value": value}
    if label in plan["edit"]:
        new_label, new_value = plan["edit"][label]
        return {"status": "edited", "label": new_label, "value": new_value}
    return {"status": "confirmed", "label": label, "value": value}


def build() -> dict:
    sources, observations = [], []
    for provider in PROVIDERS:
        rows = []
        for attr_id, category, label, value, kind, confidence in ROWS[provider]:
            review = _review(provider, label, value)
            rows.append(
                {
                    "id": attr_id,
                    "category": category,
                    "label": label,
                    "value": value,
                    "confidence": confidence,
                    "evidence_kind": kind,
                    "evidence": f"{SYNTH} ({PROVIDER_NAME[provider]} sample). "
                    "Not from a real AI conversation.",
                    "review": review,
                }
            )
            if review["status"] != "rejected":
                observations.append(
                    Observation(
                        discovery_id=f"{provider}:{attr_id}",
                        extraction_id=provider,
                        provider=provider,
                        extraction_complete=True,
                        category=category,
                        attr_id=attr_id,
                        label=review["label"],
                        value=review["value"],
                        basis=classify_basis([{"kind": kind}]),
                        confidence=confidence,
                    )
                )
        sources.append({"provider": provider, "name": PROVIDER_NAME[provider], "rows": rows})

    evidence = {
        f"{p}:{r['id']}": (r["evidence_kind"], r["evidence"])
        for s in sources
        for p, r in ((s["provider"], row) for row in s["rows"])
    }
    groups = []
    for g in reconcile(observations):
        claims = sorted(g.claims, key=lambda c: (PROVIDERS.index(c.provider), c.discovery_id))
        labels = {c.label for c in claims}
        action, edit_label, edit_value = decision_for(g.kind, labels)
        proposed = next((c for c in claims if c.discovery_id == g.proposed_discovery_id), None)
        if action == "accept":
            chosen = proposed or claims[0]
            added = [chosen.label]
        elif action == "keep_multiple":
            added = [c.label for c in claims]
        elif action == "edit":
            added = [edit_label]
        else:
            added = []
        visible = [label for label in added if label in PUBLIC_LABELS]
        outcome = "undecided" if not added else ("public" if visible else "private")
        decision = {"action": action, "added": added}
        if action == "edit":
            decision.update(label=edit_label, value=edit_value)
        if action == "accept":
            decision.update(label=chosen.label, value=chosen.value)
        present = {c.provider for c in claims}
        groups.append(
            {
                "key": g.group_key,
                "kind": g.kind,
                "category": g.category,
                "title": " / ".join(dict.fromkeys(c.label for c in claims)),
                "reason": reconciliation_service._reason(
                    g.kind, len({c.extraction_id for c in claims})
                ),
                "ambiguity": list(g.ambiguity),
                "claims": [
                    {
                        "provider": c.provider,
                        "label": c.label,
                        "value": c.value,
                        "basis": c.basis,
                        "confidence": c.confidence,
                        "evidence_kind": evidence[c.discovery_id][0],
                        "evidence": evidence[c.discovery_id][1],
                    }
                    for c in claims
                ],
                "not_mentioned_by": [p for p in PROVIDERS if p not in present],
                "decision": decision,
                "outcome": outcome,
            }
        )
    groups.sort(key=lambda g: (KINDS.index(g["kind"]), g["category"], g["key"]))

    summary = {k: sum(1 for g in groups if g["kind"] == k) for k in KINDS}
    summary["decided"] = sum(1 for g in groups if g["decision"]["action"] != "defer")
    summary["deferred"] = sum(1 for g in groups if g["decision"]["action"] == "defer")

    circles = [
        {
            "name": c["name"],
            "description": c["description"],
            "visibility": c["visibility"],
            "owner": KEYS[c["owner"]]["handle"],
            "members": [KEYS[k]["handle"] for k in c["members"]],
            "pending": [KEYS[k]["handle"] for k in c["pending"]],
        }
        for c in CIRCLES
    ]
    return {
        "synthetic": True,
        "note": "Generated by tools/demo/export_judge_demo.py. Do not edit by hand.",
        "judge_handle": KEYS["judge"]["handle"],
        "sources": sources,
        "groups": groups,
        "summary": summary,
        "circles": circles,
    }


def render(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="exit 1 if the committed file is stale")
    a = ap.parse_args()
    fresh = build()
    if a.check:
        current = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else None
        if current != fresh:
            print("judge-demo.generated.json is out of date. Run this script without --check.")
            return 1
        print("up to date")
        return 0
    OUT.write_bytes(render(fresh).encode("utf-8"))
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
