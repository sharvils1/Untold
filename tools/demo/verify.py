"""Check a seeded demo world. Read-only. Exit code 1 if any check fails.

    cd services/api
    uv run python ../../tools/demo/verify.py --local --auth-url http://127.0.0.1:54421 \
        --anon-key local-test-anon-key --api-url http://127.0.0.1:8010

Public checks need no credentials. The judge checks sign in as the judge account (DEMO_PASSWORD).
"""

import argparse
import json
import os
import sys
from pathlib import Path

import httpx
from people import ALL_PEOPLE, CIRCLES, JUDGE
from seed import LOCAL_PASSWORD, check_password, check_targets


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--auth-url", default=os.environ.get("SUPABASE_URL"))
    ap.add_argument("--anon-key", default=os.environ.get("SUPABASE_ANON_KEY"))
    ap.add_argument("--api-url", default=os.environ.get("API_URL", "http://127.0.0.1:8000"))
    ap.add_argument("--local", action="store_true")
    a = ap.parse_args()
    # Safety checks first: nothing is contacted if they fail.
    check_targets(a.auth_url, a.api_url, local=a.local, reset=False)
    pw = os.environ.get("DEMO_PASSWORD") or (LOCAL_PASSWORD if a.local else None)
    if pw and a.auth_url:
        check_password(pw, a.auth_url, a.local)
    api = a.api_url.rstrip("/")
    http = httpx.Client(timeout=30)
    failed = 0

    def check(name, ok, detail=""):
        nonlocal failed
        failed += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'}  {name} {detail}")

    for p in ALL_PEOPLE:
        r = http.get(f"{api}/api/public/profiles/{p['handle']}")
        if r.status_code != 200:
            check(f"{p['handle']} public page", False, f"HTTP {r.status_code}")
            continue
        body = r.text.lower()
        private = [s for s in p["statements"] if not s[3]]
        leaked = [s[1] for s in private if s[1].lower() in body or s[2].lower() in body]
        check(f"{p['handle']} publishes", True)
        check(f"{p['handle']} leaks no private statement", not leaked, str(leaked))
        check(f"{p['handle']} has no evidence in public output", '"evidence"' not in body)
        check(f"{p['handle']} has no email", "demo.untold.example" not in body)
        check(f"{p['handle']} is marked as a demo person", "demo account." in body)

    if a.auth_url and pw:
        r = http.post(
            f"{a.auth_url.rstrip('/')}/auth/v1/token",
            params={"grant_type": "password"},
            headers={"apikey": a.anon_key or ""},
            json={"email": JUDGE["email"], "password": pw},
        )
        if r.status_code != 200:
            check("judge sign-in", False, f"HTTP {r.status_code}")
        else:
            h = {"Authorization": f"Bearer {r.json()['access_token']}"}

            def get(path):
                return http.get(f"{api}{path}", headers=h).json()

            me = get("/api/me")
            check("judge onboarded", bool(me["onboarded_at"]))
            imports = get("/api/extraction/imports")
            check(
                "judge has a ChatGPT and a Claude source",
                {i["provider"] for i in imports} == {"chatgpt", "claude"},
            )
            rec = get("/api/reconciliation/latest")
            kinds = {g["kind"] for g in rec["groups"]}
            check(
                "reconciliation found all four kinds",
                kinds == {"agreement", "variation", "contradiction", "unique"},
                str(sorted(kinds)),
            )
            check("reconciliation is current", rec["stale"] is False)
            published = json.loads(
                (
                    Path(__file__).resolve().parents[2]
                    / "apps/web/src/copy/judge-demo.generated.json"
                ).read_text(encoding="utf-8")
            )["summary"]
            live = {k: rec["summary"][k] for k in published}
            check(
                "the public walkthrough matches the live reconciliation",
                live == published,
                f"live={live} walkthrough={published}",
            )
            attrs = get("/api/identity")["attributes"]
            vis = {x["visibility"] for x in attrs}
            check("identity has private and public statements", {"private", "public"} <= vis)
            check("judge has cards", len(get("/api/cards")["cards"]) > 0)
            pub = get("/api/me/public-profile")
            check("judge page is published", pub["published"] is True)
            people = {k: get(f"/api/people/{k}") for k in ("following", "followers")}
            check("judge follows and is followed", all(people.values()))
            mine = get("/api/circles")
            names = {c["name"] for c in mine["member"]}
            check("judge belongs to a Circle", len(names) >= 1, str(sorted(names)))
            check("judge has notifications", get("/api/notifications")["items"] != [])
            avatars = get("/api/avatars")["avatars"]
            print(f"INFO  judge avatars: {len(avatars)} (seed with --avatar to create one)")
    check("expected Circles are defined", len(CIRCLES) >= 5)
    print("ok" if not failed else f"{failed} check(s) failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
