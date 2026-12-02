"""Seed the UNTOLD demo world through the public API. Nothing here touches the database directly.

Every person, statement and Circle is FICTIONAL and written for this demo (tools/demo/people.py).
No real personal data, no real conversation history, and no AI output is used or pretended. The
judge account's two source submissions are SYNTHETIC replies (tools/demo/judge_replies.py), imported,
reviewed and reconciled through the real endpoints.

Avatars: created only with --avatar (the judge and a few featured people) or --avatar-all, and only
when the API reports that image generation is available. Against a real OpenAI key that is a
genuine generation. On the local stack the provider is the FAKE test provider, so the "avatar" is a
drawn gradient and must be described that way. People without an avatar show the app's monogram.

    cd services/api
    uv run python ../../tools/demo/seed.py --plan     # print what would be created, touch nothing
    uv run python ../../tools/demo/seed.py            # create what is missing (safe to repeat)
    uv run python ../../tools/demo/seed.py --reset    # LOCAL stack only: delete the demo accounts, recreate

Environment (hosted Supabase) or flags (local test stack, see docs/demo/README.md):
    SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY   --auth-url/--anon-key/--service-key
    API_URL (default http://127.0.0.1:8000)                       --api-url
    DEMO_PASSWORD (required for a hosted project; local default below)
The service role key is used only to create the demo users and is never printed.

Idempotent: an account that already exists and is published is left unchanged. Follows and
connections are idempotent in the database, Circles are matched by owner and name, and joins are
idempotent. Nothing outside the demo accounts (emails ending in @demo.untold.example) is touched.
"""

import argparse
import ipaddress
import json
import os
import sys
import time
from urllib.parse import urlparse

import httpx
from judge_replies import (
    EDITED_CONTRADICTION,
    PUBLIC_LABELS,
    REVIEW,
    reply,
)
from people import (
    ALL_PEOPLE,
    CIRCLES,
    CONNECTIONS,
    DEMO_DOMAIN,
    FOLLOWS,
    JUDGE,
    KEYS,
)

LOCAL_PASSWORD = "demo-passw0rd-untold"  # local test stack only
PHRASE = "DELETE MY ACCOUNT"
PROMOTABLE = ("accept", "edit", "keep_multiple")


class DemoSafetyError(RuntimeError):
    """A safety rule was about to be broken. Raised explicitly, so it holds under python -O."""


def demo_identity_ok(person) -> bool:
    """True only for one of the exact demo identities defined in people.py."""
    known = KEYS.get(person.get("key"))
    return (
        known is not None
        and person.get("email") == known["email"]
        and known["email"].endswith("@" + DEMO_DOMAIN)
    )


class Seed:
    def __init__(self, auth_url, api_url, anon_key, service_key, password):
        self.auth = auth_url.rstrip("/")
        self.api = api_url.rstrip("/")
        self.anon, self.service, self.password = anon_key or "", service_key, password
        self.http = httpx.Client(timeout=60)
        # Destructive actions are allowed only when BOTH endpoints are genuinely local.
        self.local = is_local_url(auth_url) and is_local_url(api_url)

    # ---- auth ----
    def create_user(self, p) -> None:
        if not demo_identity_ok(p):  # never create anything else
            raise DemoSafetyError("refusing to create an account that is not a demo identity")
        meta = {"display_name": p["name"]}
        if self.service:
            r = self.http.post(
                f"{self.auth}/auth/v1/admin/users",
                headers={"Authorization": f"Bearer {self.service}", "apikey": self.service},
                json={
                    "email": p["email"],
                    "password": self.password,
                    "email_confirm": True,
                    "user_metadata": meta,
                },
            )
        else:
            r = self.http.post(
                f"{self.auth}/auth/v1/signup",
                headers={"apikey": self.anon},
                json={"email": p["email"], "password": self.password, "data": meta},
            )
        if r.status_code not in (200, 201, 422):
            sys.exit(f"could not create {p['key']}: HTTP {r.status_code}")

    def sign_in(self, p):
        r = self.http.post(
            f"{self.auth}/auth/v1/token",
            params={"grant_type": "password"},
            headers={"apikey": self.anon or self.service or ""},
            json={"email": p["email"], "password": self.password},
        )
        if r.status_code != 200:
            return None
        return r.json()["access_token"]

    # ---- api ----
    def call(self, token, method, path, expect=(200, 201, 202, 204), **kw):
        r = self.http.request(
            method, f"{self.api}{path}", headers={"Authorization": f"Bearer {token}"}, **kw
        )
        if r.status_code not in expect:
            sys.exit(f"{method} {path} -> HTTP {r.status_code} {r.text[:200]}")
        return r

    def attempt(self, token, method, path, **kw):
        """Like call, but a refusal (cooldown, limit) is reported and skipped, not fatal."""
        r = self.http.request(
            method, f"{self.api}{path}", headers={"Authorization": f"Bearer {token}"}, **kw
        )
        if r.status_code >= 400:
            print(f"  skipped {method} {path.split('?')[0]}: HTTP {r.status_code}")
            return None
        return r

    def delete_account(self, token, person):
        # Reset deletes only the exact demo identities, and only on a local stack.
        if not self.local:
            raise DemoSafetyError("refusing to delete accounts: the stack is not local")
        if not demo_identity_ok(person):
            raise DemoSafetyError("refusing to delete an account that is not a demo identity")
        return self.call(
            token,
            "POST",
            "/api/account/delete",
            json={"confirm": True, "phrase": PHRASE},
            expect=(204,),
        )

    # ---- one person ----
    def build(self, p, with_avatar: bool):
        token = p["token"]
        known = {i["id"] for i in self.call(token, "GET", "/api/interests").json()}
        self.call(
            token,
            "PUT",
            "/api/me/profile",
            json={
                "display_name": p["name"],
                "introduction": p["intro"],
                "interests": [i for i in p["interests"] if i in known],
            },
        )
        if p["key"] == JUDGE["key"]:
            self.judge_journey(token)
        for category, label, value, public in p["statements"]:
            a = self.call(
                token,
                "POST",
                "/api/identity/attributes",
                json={"category": category, "label": label, "value": value},
            ).json()
            if public:
                self.make_public(token, a)
        rev = self.call(token, "GET", "/api/identity").json()["revision"]
        made = self.call(
            token, "POST", "/api/cards/generate", json={"expected_identity_revision": rev}
        ).json()
        self.theme_first_card(token, p, made.get("created") or [])
        avatar_id = None
        if with_avatar and p["avatar"]:
            avatar_id = self.make_avatar(token, p["avatar"])
        self.call(token, "PUT", "/api/me/public-profile/handle", json={"handle": p["handle"]})
        shown = self.call(token, "GET", "/api/me/public-profile").json()
        # Only cards whose statements are all public can be shown on a public page.
        card_ids = [c["id"] for c in shown["cards"] if c["publishable"]][:2]
        choices = {
            "show_display_name": True,
            "show_introduction": True,
            "show_interests": True,
            "card_ids": card_ids,
            "avatar_id": avatar_id,
        }
        prev = self.call(token, "POST", "/api/me/public-profile/preview", json=choices).json()
        self.call(
            token,
            "POST",
            "/api/me/public-profile/publish",
            json={"choices": choices, "preview_hash": prev["preview_hash"], "confirm": True},
        )

    def make_public(self, token, attribute):
        self.call(
            token,
            "PATCH",
            f"/api/identity/attributes/{attribute['id']}",
            json={
                "expected_version": attribute["version"],
                "visibility": "public",
                "confirm_public": True,
            },
        )

    def theme_first_card(self, token, p, cards):
        """Give the first card the person's palette and motif, through the normal card edit."""
        if not p.get("art") or not cards:
            return
        palette, motif = p["art"]
        c = cards[0]
        self.attempt(
            token,
            "PATCH",
            f"/api/cards/{c['id']}",
            json={
                "expected_version": c["version"],
                "art": {"palette": palette, "motif": motif},
            },
        )

    def make_avatar(self, token, spec):
        status = self.call(token, "GET", "/api/ai/status").json()
        if not status.get("image", {}).get("available"):
            print("  avatar skipped: image generation is not available (honest: none is faked)")
            return None
        body = {"mode": "archetype", **spec}
        prev = self.call(token, "POST", "/api/avatars/preview", json=body).json()
        r = self.call(
            token,
            "POST",
            "/api/avatars",
            data=body
            | {
                "prompt_hash": prev["prompt_hash"],
                "photo_consent": "true",
                "consent_version": "photo-consent-1",
            },
        )
        aid = r.json()["id"]
        for _ in range(90):
            a = self.call(token, "GET", f"/api/avatars/{aid}").json()
            if a["status"] == "succeeded":
                self.call(token, "POST", f"/api/avatars/{aid}/select", json={})
                return aid
            if a["status"] == "failed":
                print("  avatar generation failed; continuing without one")
                return None
            time.sleep(2)
        return None

    # ---- the judge's identity journey, through the real endpoints ----
    def judge_journey(self, token):
        extractions = {}
        for provider in ("chatgpt", "claude"):
            prompt = self.call(
                token, "GET", "/api/extraction/prompt", params={"provider": provider}
            ).json()
            doc = reply(provider, prompt["extraction_id"])
            res = self.call(
                token,
                "POST",
                "/api/extraction/imports",
                json={"provider": provider, "text": json.dumps(doc)},
            ).json()
            extractions[provider] = res["extraction"]["extraction_id"]
            self.review(token, provider, extractions[provider])
        run = self.call(token, "POST", "/api/reconciliation/runs", json={}).json()["run"]
        view = self.call(token, "GET", "/api/reconciliation/latest").json()
        for group in view["groups"]:
            self.decide_group(token, run["id"], group)

    def review(self, token, provider, extraction_id):
        plan = REVIEW[provider]
        found = self.call(token, "GET", f"/api/extraction/imports/{extraction_id}").json()
        for d in found["discoveries"]:
            if d["label"] in plan["reject"]:
                body = {"action": "reject"}
            elif d["label"] in plan["edit"]:
                label, value = plan["edit"][d["label"]]
                body = {"action": "edit", "label": label, "value": value}
            else:
                body = {"action": "confirm"}
            self.call(token, "PATCH", f"/api/review/discoveries/{d['id']}", json=body)

    def decide_group(self, token, run_id, group):
        claims = group["claims"]
        if all(c["discovery_status"] == "rejected" for c in claims):
            return
        labels = {c["label"] for c in claims}
        kind = group["kind"]
        body = {"run_id": run_id, "action": "accept", "expected_decision_id": None}
        if "Slow, careful craft" in labels:
            body["action"] = "defer"  # left undecided on purpose: a visible open question
        elif kind == "variation":
            body["action"] = "keep_multiple"
            body["chosen_discovery_ids"] = [c["discovery_id"] for c in claims]
        elif kind == "contradiction":
            body["action"] = "edit"
            body["label"], body["value"] = EDITED_CONTRADICTION
        decided = self.call(
            token, "POST", f"/api/reconciliation/groups/{group['id']}/decisions", json=body
        ).json()
        if body["action"] in PROMOTABLE:
            self.call(
                token,
                "POST",
                "/api/identity/promotions",
                json={
                    "group_id": group["id"],
                    "run_id": run_id,
                    "decision_id": decided["decision"]["id"],
                    "confirm": True,
                },
            )
            for a in self.call(token, "GET", "/api/identity").json()["attributes"]:
                if a["label"] in PUBLIC_LABELS and a["visibility"] == "private":
                    self.make_public(token, a)

    # ---- social graph ----
    def follows(self, tokens):
        for who, whom in FOLLOWS:
            self.attempt(tokens[who], "POST", f"/api/follows/{KEYS[whom]['handle']}", json={})

    def connections(self, tokens):
        for who, whom, outcome in CONNECTIONS:
            r = self.attempt(
                tokens[who], "POST", "/api/connections", json={"handle": KEYS[whom]["handle"]}
            )
            if r is None:
                continue
            state = r.json()
            if outcome == "accepted" and state["state"] == "pending_out":
                self.attempt(
                    tokens[whom], "POST", f"/api/connections/{state['id']}/accept", json={}
                )

    def circles(self, tokens):
        for c in CIRCLES:
            owner = tokens[c["owner"]]
            mine = self.call(owner, "GET", "/api/circles").json()["member"]
            found = next(
                (m for m in mine if m["name"] == c["name"] and m["my_role"] == "owner"), None
            )
            if found:
                cid = found["id"]
            else:
                made = self.call(
                    owner,
                    "POST",
                    "/api/circles",
                    json={
                        "name": c["name"],
                        "description": c["description"],
                        "visibility": c["visibility"],
                    },
                )
                cid = made.json()["id"]
            waiting = False
            for key in c["members"]:
                r = self.attempt(tokens[key], "POST", f"/api/circles/{cid}/join", json={})
                waiting = waiting or (r is not None and r.json().get("state") == "requested")
            for key in c["pending"]:
                self.attempt(tokens[key], "POST", f"/api/circles/{cid}/join", json={})
            if waiting:
                handles = {KEYS[k]["handle"] for k in c["members"]}
                detail = self.call(owner, "GET", f"/api/circles/{cid}").json()
                for req in detail.get("requests") or []:
                    if req["person"]["handle"] in handles:
                        self.attempt(owner, "POST", f"/api/circles/requests/{req['id']}/approve")

    def settle_notices(self, tokens):
        """The owner of a private Circle answered some join requests. Mark those notices read, so
        what stays unread is what still needs an answer."""
        for c in CIRCLES:
            if c["visibility"] != "private":
                continue
            owner = tokens[c["owner"]]
            answered = {KEYS[k]["handle"] for k in c["members"]}
            seen = self.call(owner, "GET", "/api/notifications").json()["items"]
            ids = [
                n["id"]
                for n in seen
                if n["kind"] == "circle_join_request"
                and not n["read"]
                and n["actor"]["handle"] in answered
            ]
            if ids:
                self.attempt(owner, "POST", "/api/notifications/read", json={"ids": ids})


def is_local_url(url) -> bool:
    """True only for a genuine loopback endpoint: http(s) to localhost or a loopback IP.

    Anything that could make the real host differ from the one a parser reports is not local:
    user info, backslashes, whitespace or control characters, a malformed port, no scheme.
    """
    if not isinstance(url, str) or not url or url != url.strip():
        return False
    if "\\" in url or "@" in url or any(ord(c) <= 32 or ord(c) == 127 for c in url):
        return False
    try:
        parts = urlparse(url)
        host = parts.hostname
        parts.port  # noqa: B018  (raises ValueError for a malformed port)
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not host:
        return False
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def check_targets(auth_url, api_url, *, local: bool, reset: bool) -> None:
    """--local and --reset are for a local stack only: both URLs must be genuine loopback.

    Raises SystemExit (not assert), so the rule holds under python -O. A URL of None is skipped.
    """
    if not (local or reset):
        return
    flag = "--reset" if reset else "--local"
    for name, url in (("auth", auth_url), ("API", api_url)):
        if url is not None and not is_local_url(url):
            sys.exit(
                f"{flag} is for a local stack only, but the {name} URL is not a loopback address. "
                "Nothing was contacted."
            )


def check_password(password: str, auth_url: str, local_flag: bool) -> None:
    """The published local password must never reach a hosted project, and --local must never be
    pointed at one."""
    local = is_local_url(auth_url)
    if local_flag and not local:
        sys.exit("--local is only for a local stack, but the auth URL is not a loopback address")
    if not local:
        if password == LOCAL_PASSWORD:
            sys.exit("DEMO_PASSWORD is the published local password. Choose a different one.")
        if len(password) < 16:
            sys.exit("DEMO_PASSWORD must be at least 16 characters for a hosted project.")


def plan() -> None:
    print(f"people: {len(ALL_PEOPLE)} (including the judge account, handle {JUDGE['handle']})")
    for p in ALL_PEOPLE:
        shown = sum(1 for s in p["statements"] if s[3])
        print(
            f"  {p['handle']:<15} {len(p['statements'])} statements ({shown} public), "
            f"avatar={'featured' if p['featured'] else 'with --avatar-all' if p['avatar'] else 'monogram'}"
        )
    print(f"follows: {len(FOLLOWS)}  connections: {len(CONNECTIONS)}  circles: {len(CIRCLES)}")
    for c in CIRCLES:
        print(
            f"  {c['visibility']:<7} {c['name']} (owner {c['owner']}, {len(c['members'])} members)"
        )
    print("Nothing was contacted or changed (--plan).")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--auth-url", default=os.environ.get("SUPABASE_URL"))
    ap.add_argument("--anon-key", default=os.environ.get("SUPABASE_ANON_KEY"))
    ap.add_argument("--service-key", default=os.environ.get("SUPABASE_SERVICE_ROLE_KEY"))
    ap.add_argument("--api-url", default=os.environ.get("API_URL", "http://127.0.0.1:8000"))
    ap.add_argument("--local", action="store_true", help="local test stack: default password")
    ap.add_argument(
        "--reset", action="store_true", help="LOCAL stack only: delete demo accounts first"
    )
    ap.add_argument("--avatar", action="store_true", help="avatars for the judge and featured few")
    ap.add_argument("--avatar-all", action="store_true", help="avatars for everyone who has a spec")
    ap.add_argument("--plan", action="store_true", help="print what would be created and stop")
    a = ap.parse_args()
    if a.plan:
        plan()
        return 0
    if not a.auth_url:
        sys.exit("set SUPABASE_URL or pass --auth-url")
    check_targets(a.auth_url, a.api_url, local=a.local, reset=a.reset)  # before any request
    password = os.environ.get("DEMO_PASSWORD") or (LOCAL_PASSWORD if a.local else None)
    if not password:
        sys.exit("set DEMO_PASSWORD (hosted projects have no default demo password)")
    check_password(password, a.auth_url, a.local)
    s = Seed(a.auth_url, a.api_url, a.anon_key, a.service_key, password)
    tokens = {}
    for p in ALL_PEOPLE:
        token = s.sign_in(p)
        if token and a.reset:
            s.delete_account(token, p)
            print(f"{p['key']}: deleted")
            token = None
        fresh = token is None
        if fresh:
            s.create_user(p)
            token = s.sign_in(p)
            if token is None:
                sys.exit(f"{p['key']}: created but cannot sign in (email confirmation required?)")
        p["token"], tokens[p["key"]] = token, token
        s.call(token, "GET", "/api/me")
        if fresh:
            wants = a.avatar_all or (a.avatar and p["featured"])
            s.build(p, bool(wants))
            print(f"{p['key']}: seeded as /u/{p['handle']}")
        else:
            pub = s.call(token, "GET", "/api/me/public-profile").json()
            if not pub["published"]:
                sys.exit(
                    f"{p['key']}: exists but is half-seeded. On a local stack run again with "
                    "--reset. On a hosted project, sign in as that demo account, delete it from "
                    "Account, and run again."
                )
            print(
                f"{p['key']}: already exists, left unchanged (--reset rebuilds, local stack only)"
            )
    s.follows(tokens)
    s.connections(tokens)
    s.circles(tokens)
    s.settle_notices(tokens)
    print("social graph and Circles are in place")
    print("done. Sign in with the demo emails and the demo password.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
