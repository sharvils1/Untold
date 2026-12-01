"""Seed the UNTOLD demo accounts through the public API. Nothing here touches the database directly.

Every person, statement and Circle is FICTIONAL and written for this demo. No real personal data,
no real conversation history, and no AI output is used or pretended. Statements are "written by
you" attributes, so cards come from the deterministic generator. An avatar is created only when the
API reports that image generation is available (`--avatar`). Against a real OpenAI key that is a
genuine generation. On the local stack the provider is the FAKE test provider, so the "avatar" is a
drawn gradient placeholder, not AI art, and must be described that way in a demo.

    cd services/api
    uv run python ../../tools/demo/seed.py            # create (skips accounts that already exist)
    uv run python ../../tools/demo/seed.py --reset    # delete the demo accounts, then recreate

Environment (hosted Supabase) or flags (local test stack, see docs/demo/README.md):
    SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY   --auth-url/--anon-key/--service-key
    API_URL (default http://127.0.0.1:8000)                       --api-url
    DEMO_PASSWORD (required for a hosted project; local default below)
The service role key is used only to create the demo users and is never printed.
"""

import argparse
import os
import sys
import time

import httpx

LOCAL_PASSWORD = "demo-passw0rd-untold"  # local test stack only
PHRASE = "DELETE MY ACCOUNT"
NOTE = "Demo account. A fictional person written for the UNTOLD demo."

PEOPLE = [
    {
        "key": "mira",
        "email": "mira@demo.untold.example",
        "name": "Mira Vale",
        "handle": "mira_vale",
        "intro": f"{NOTE} Keeps a lantern by the window and a list of unfinished maps.",
        "interests": ["mythology", "writing", "books"],
        "statements": [
            (
                "interest",
                "Folklore",
                "Collects local ghost stories and the reasons people told them.",
                True,
            ),
            (
                "interest",
                "Hand-drawn maps",
                "Draws maps of places that only exist in stories.",
                True,
            ),
            (
                "goal",
                "Finish a novel",
                "Wants to finish a first novel about a lighthouse keeper.",
                True,
            ),
            ("personality_trait", "Night thinker", "Thinks best on long walks after dark.", True),
            (
                "custom",
                "Private worry",
                "A note that stays private and never reaches the public page.",
                False,
            ),
        ],
        "avatar": {"archetype": "keeper", "palette": "ink", "motif": "lantern", "mood": "calm"},
    },
    {
        "key": "oren",
        "email": "oren@demo.untold.example",
        "name": "Oren Hale",
        "handle": "oren_hale",
        "intro": f"{NOTE} Builds small instruments and listens to rooms.",
        "interests": ["music", "crafts", "art"],
        "statements": [
            ("interest", "Field recording", "Records the sound of empty buildings at dawn.", True),
            ("interest", "Hand-drawn maps", "Sketches sound maps of the places he records.", True),
            ("goal", "Build a tiny organ", "Wants to build a pocket-sized pipe organ.", True),
            (
                "personality_trait",
                "Patient listener",
                "Waits for the quiet part before speaking.",
                True,
            ),
        ],
        "avatar": None,
    },
    {
        "key": "juniper",
        "email": "juniper@demo.untold.example",
        "name": "Juniper Ash",
        "handle": "juniper_ash",
        "intro": f"{NOTE} Gardens at night and reads old almanacs.",
        "interests": ["nature", "mythology", "books"],
        "statements": [
            (
                "interest",
                "Folklore",
                "Reads almanacs for the weather lore and the superstitions.",
                True,
            ),
            (
                "interest",
                "Moon gardening",
                "Plants by the phases of the moon, mostly for the ritual.",
                True,
            ),
            (
                "personality_trait",
                "Collector of small rituals",
                "Keeps a notebook of daily rituals from strangers.",
                True,
            ),
        ],
        "avatar": None,
    },
]
CIRCLE = {
    "name": "Lantern Readers",
    "description": "A demo Circle for people who read and tell stories after dark.",
    "visibility": "public",
}


class Seed:
    def __init__(self, auth_url, api_url, anon_key, service_key, password):
        self.auth = auth_url.rstrip("/")
        self.api = api_url.rstrip("/")
        self.anon, self.service, self.password = anon_key or "", service_key, password
        self.http = httpx.Client(timeout=60)

    # ---- auth ----
    def create_user(self, p) -> None:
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

    def delete_account(self, token):
        return self.call(
            token,
            "POST",
            "/api/account/delete",
            json={"confirm": True, "phrase": PHRASE},
            expect=(204,),
        )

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
        for category, label, value, public in p["statements"]:
            a = self.call(
                token,
                "POST",
                "/api/identity/attributes",
                json={"category": category, "label": label, "value": value},
            ).json()
            if public:
                self.call(
                    token,
                    "PATCH",
                    f"/api/identity/attributes/{a['id']}",
                    json={
                        "expected_version": a["version"],
                        "visibility": "public",
                        "confirm_public": True,
                    },
                )
        rev = self.call(token, "GET", "/api/identity").json()["revision"]
        self.call(token, "POST", "/api/cards/generate", json={"expected_identity_revision": rev})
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

    def social(self, tokens, ids):
        mira, oren, juniper = tokens["mira"], tokens["oren"], tokens["juniper"]
        self.call(oren, "POST", "/api/follows/mira_vale", json={})
        self.call(juniper, "POST", "/api/follows/mira_vale", json={})
        self.call(mira, "POST", "/api/follows/oren_hale", json={})
        cid0 = self.call(oren, "POST", "/api/connections", json={"handle": "mira_vale"}).json()[
            "id"
        ]
        self.call(mira, "POST", f"/api/connections/{cid0}/accept", json={})
        self.call(juniper, "POST", "/api/connections", json={"handle": "mira_vale"})  # left pending
        cid = self.call(mira, "POST", "/api/circles", json=CIRCLE).json()["id"]
        self.call(oren, "POST", f"/api/circles/{cid}/join", json={})
        self.call(juniper, "POST", f"/api/circles/{cid}/join", json={})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--auth-url", default=os.environ.get("SUPABASE_URL"))
    ap.add_argument("--anon-key", default=os.environ.get("SUPABASE_ANON_KEY"))
    ap.add_argument("--service-key", default=os.environ.get("SUPABASE_SERVICE_ROLE_KEY"))
    ap.add_argument("--api-url", default=os.environ.get("API_URL", "http://127.0.0.1:8000"))
    ap.add_argument("--local", action="store_true", help="local test stack: default password")
    ap.add_argument("--reset", action="store_true", help="delete the demo accounts first")
    ap.add_argument("--avatar", action="store_true", help="generate an avatar if available")
    a = ap.parse_args()
    if not a.auth_url:
        sys.exit("set SUPABASE_URL or pass --auth-url")
    password = os.environ.get("DEMO_PASSWORD") or (LOCAL_PASSWORD if a.local else None)
    if not password:
        sys.exit("set DEMO_PASSWORD (hosted projects have no default demo password)")
    s = Seed(a.auth_url, a.api_url, a.anon_key, a.service_key, password)
    tokens, ids = {}, {}
    for p in PEOPLE:
        token = s.sign_in(p)
        if token and a.reset:
            s.delete_account(token)
            print(f"{p['key']}: deleted")
            token = None
        fresh = token is None
        if fresh:
            s.create_user(p)
            token = s.sign_in(p)
            if token is None:
                sys.exit(f"{p['key']}: created but cannot sign in (email confirmation required?)")
        p["token"], tokens[p["key"]] = token, token
        ids[p["key"]] = s.call(token, "GET", "/api/me").json()["user_id"]
        if fresh:
            s.build(p, a.avatar)
            print(f"{p['key']}: seeded as /u/{p['handle']}")
        else:
            pub = s.call(token, "GET", "/api/me/public-profile").json()
            if not pub["published"]:
                sys.exit(f"{p['key']}: exists but is half-seeded. Run again with --reset.")
            print(f"{p['key']}: already exists, left unchanged (use --reset to rebuild)")
    circles = s.call(tokens["mira"], "GET", "/api/circles").json()
    if not circles["member"]:
        s.social(tokens, ids)
        print("social graph and Circle created")
    else:
        print("social data already present")
    print("done. Sign in with the demo emails and the demo password.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
