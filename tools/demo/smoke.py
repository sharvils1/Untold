"""Production smoke test. Read-only: it sends no credentials and writes nothing.

    uv run python tools/demo/smoke.py --api https://api.example.com --web https://app.example.com \
        [--handle mira_vale]

Checks that the API and web app are up and wired together, that private routes refuse anonymous
requests, that API docs are off in production, and (with --handle) that a published public page
renders while an unknown one is a real 404. Exit code 1 if any check fails.
"""

import argparse
import sys

import httpx


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", required=True)
    ap.add_argument("--web", required=True)
    ap.add_argument("--handle", help="a published handle to expect")
    ap.add_argument("--allow-docs", action="store_true", help="skip the docs-off check")
    a = ap.parse_args()
    api, web = a.api.rstrip("/"), a.web.rstrip("/")
    http = httpx.Client(timeout=20, follow_redirects=False)
    failed = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failed
        failed += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'}  {name} {detail}")

    def get(url: str):
        try:
            return http.get(url)
        except httpx.HTTPError as e:
            check(f"reach {url}", False, type(e).__name__)
            return None

    r = get(f"{api}/api/health")
    check("api liveness", bool(r) and r.status_code == 200 and r.json() == {"status": "ok"})
    r = get(f"{api}/api/ready")
    check(
        "api readiness (database, roles)",
        bool(r) and r.status_code == 200,
        f"HTTP {r.status_code}" if r else "",
    )
    r = get(f"{api}/api/me")
    check("private route refuses anonymous", bool(r) and r.status_code == 401)
    if not a.allow_docs:
        r = get(f"{api}/api/docs")
        check("api docs are off", bool(r) and r.status_code == 404)
    r = get(f"{api}/api/public/profiles/no-such-handle-zz")
    check("unknown public profile is 404", bool(r) and r.status_code == 404)
    r = get(f"{web}/")
    check("web home renders", bool(r) and r.status_code == 200)
    r = get(f"{web}/sign-in")
    check("web sign-in renders", bool(r) and r.status_code == 200)
    r = get(f"{web}/app")
    check(
        "web /app redirects anonymous to sign-in",
        bool(r)
        and r.status_code in (302, 303, 307, 308)
        and "/sign-in" in r.headers.get("location", ""),
    )
    r = get(f"{web}/u/no-such-handle-zz")
    check("web unknown page is 404", bool(r) and r.status_code == 404)
    if a.handle:
        r = get(f"{api}/api/public/profiles/{a.handle}")
        check(f"api public profile {a.handle}", bool(r) and r.status_code == 200)
        if r is not None and r.status_code == 200:
            body = r.text
            check(
                "public body has no private fields",
                all(k not in body for k in ("user_id", "evidence", "@")),
            )
        r = get(f"{web}/u/{a.handle}")
        check(f"web public page /u/{a.handle}", bool(r) and r.status_code == 200)
    print("FAILED" if failed else "ALL PASSED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
