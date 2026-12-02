# Final release candidate report

Base: commit `bca52db` (spec 10). This report covers the release-candidate commits after it. Environment: Windows, PowerShell, Node 22.18, pnpm 10.15, uv with CPython 3.12, PostgreSQL 17 (throwaway local instance), Microsoft Edge.

**Nothing here ran against real Supabase, real OpenAI or a real host.** "Local stack" means a throwaway PostgreSQL with a Supabase shim, the Supabase Auth test double (`tests/e2e/fake_supabase_auth.py`), the real API and the real Next.js production build, with a fake AI provider and an in-memory image store.

## What changed in the release candidate

| Area | Change |
|---|---|
| Account deletion | `POST /api/account/delete` (typed phrase `DELETE MY ACCOUNT` plus `confirm: true`), `/app/account` page, `/goodbye`. Order: delete stored pictures (stops with 502 and deletes nothing if storage fails), erase identity, delete the Supabase Auth user through `app/account/admin.py` (the only Auth admin caller, service role key, 404 counts as already deleted), clear tombstones. Cascades remove every other row. Without the service key it answers 503 and deletes nothing |
| Readiness | `GET /api/ready` checks the database and both role switches (`authenticated`, `anon`) |
| Bug fix | Public pages with a malformed handle (for example a hyphen) returned a soft 404 with HTTP 200. The proxy now guards every `/u/<segment>` path. Found by the new smoke test |
| Demo | `tools/demo/seed.py` (three fictional people, public pages, cards, a Circle, follows, a connection, a pending request; idempotent, `--reset`), `tools/demo/sample_reply.py` (synthetic, labelled reply for any extraction prompt), demo mode in the local stack (`UNTOLD_DEMO_SEED=1`) |
| Smoke test | `tools/demo/smoke.py`, read-only production checks |
| Docs | `README.md`, `LICENSE` (MIT), `docs/deployment.md`, `docs/demo/README.md`, `docs/architecture/overview.md`, `docs/kiro-usage/README.md`, migration table in `database/README.md` |

## Verification results

| Check | Command | Result |
|---|---|---|
| API, database and property tests | `cd services/api && REQUIRE_DB_TESTS=1 uv run pytest -q` | **1253 passed, 5 skipped** (skips are the opt-in live Supabase and OpenAI tests). Includes 18 new account-deletion and readiness tests |
| Ruff | `uv run ruff check . ../../tests ../../tools/demo`, `ruff format --check` | clean (163 files) |
| TypeScript | `pnpm typecheck` (web, ui, card-renderer) | clean |
| ESLint | `pnpm lint` | clean |
| Unit and component tests | `pnpm test` | web **303 passed, 1 skipped**; ui **44 passed**; card-renderer **37 passed** |
| Prettier | `pnpm format:check` | clean (one pre-existing QA script reformatted) |
| Production build | `pnpm --filter web build` | succeeded |
| Browser regression | `pnpm e2e` (Edge) | **29 passed**, including the new `account-deletion.spec.ts` |
| Smoke test, local stack with demo seed | `tools/demo/smoke.py --handle mira_vale --allow-docs` | **all 11 checks passed**. "API docs are off" fails locally as expected (`APP_ENV=test`) |
| Demo seed | run twice against the local stack, then `--reset` | creates, skips on rerun, and rebuilds through real account deletion |
| Project MCP server | `list_specs`, `check_public_routes` called from Kiro | worked; no public-route findings |

Account deletion was also checked in the browser: after deletion the public page is a real 404, `/app` redirects to sign-in, and the old password is rejected. Screenshots: `docs/kiro-usage/screenshots/final-qa/`.

One run of `pnpm e2e` failed during this work because `UNTOLD_DEMO_SEED` was left set in the shell, so the social test found seeded people on a Discover page it expected to be empty. The test was right. The demo guide now warns about it.

## Known limitations

- **Live services not verified.** Supabase Auth, RLS with the real `authenticator` setup, the role grants, Storage and the Auth admin delete call have run only against the shim and the test double. OpenAI text and image calls have run only against the fake provider. The opt-in live tests exist (`pytest -m live`) and have not been run.
- **Account deletion and tokens.** The access token of a deleted user stays cryptographically valid until it expires (Supabase default one hour). It can reach nothing, since every row is gone. The browser session cookies are cleared on deletion.
- **Retention.** After account deletion only `media_tombstones` rows may remain (a storage path that starts with the old user id, no content), and only until the maintenance job confirms the object is deleted.
- **Identity erase has no UI.** It exists as `POST /api/identity/erase`. Account deletion has a UI.
- **Unticked spec tasks.** Spec 02 (1/5), 03 (8/9), 04 (8/9), 08 (1/3), 11 (0/7), 12 (0/8). Spec 11's account deletion is now built but its tasks were not re-scoped or ticked. Gamification (XP, levels, achievements, quests from spec 12) is **not implemented**, although `product.md` lists it.
- **Abuse protection.** No CAPTCHA, no per-IP limits, no sign-up limits beyond Supabase's own, no reporting or moderation queue. A new account gets a fresh AI allowance.
- **Discovery** reads every published profile per call. Fine at demo scale only.
- **Soft 404 inside `/app`.** Private app pages that call `notFound()` stream with HTTP 200 (public pages are fixed).
- **Local demo avatar** is a gradient drawn by the fake provider. The public page does not label it, so say so in a demo.
- **Hooks and custom agents** are configured but have no recorded run.
- **Not tested:** Safari, Firefox, screen readers, real mobile devices.
- `.kiro/settings/mcp.json` was not committed at this report, and was committed afterwards in `ea60c1b` (it contains no secrets: a `uv run` command and an auto-approve list).

## Devpost submission checklist

- [ ] Public GitHub repository with the full history and the root `.kiro/` directory (steering, specs, hooks, agents). Decide whether to commit `.kiro/settings/mcp.json`.
- [ ] Open-source license visible in the repo About section (MIT, `LICENSE`). Confirm the copyright line ("The UNTOLD authors") or put your name.
- [ ] Deployed URL working (`docs/deployment.md`), smoke test passing against it.
- [ ] Demo accounts seeded on the deployment; password shared with judges in the submission form, not the repo.
- [ ] Video of about three minutes (`docs/demo/README.md` outline), uploaded publicly (YouTube or Vimeo). Label seeded and synthetic content on screen.
- [ ] Description: what it does, how it was built, Kiro usage (copy from `docs/kiro-usage/README.md`, and do not claim hooks, agents or Powers as used unless you record a run first), challenges, what is next.
- [ ] Category and Kiroween theme selected; screenshots attached (`docs/kiro-usage/screenshots/`).
- [ ] Testing instructions for judges (`docs/demo/README.md`, "Judge testing instructions").
- [ ] State clearly that live AI may be off and that the demo people are fictional.
