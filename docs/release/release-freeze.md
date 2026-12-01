# Release freeze report

Frozen at the commit that contains this file (see `git log -1 -- docs/release/release-freeze.md`). No product functionality was added in this pass. The only code change is an opt-in label for demo content. Nothing was pushed, no remote was configured, and the parent repository was not touched.

Still true: **nothing has run against real Supabase, real OpenAI or a real host.** Everything below ran on the local stack (throwaway PostgreSQL with a Supabase shim, a Supabase Auth test double, a fake AI provider).

## 1. Demo transparency

| Content | How it is distinguishable |
|---|---|
| Seeded people (Mira Vale, Oren Hale, Juniper Ash) | Every introduction starts "Demo account. A fictional person written for the UNTOLD demo." With `NEXT_PUBLIC_DEMO_SEEDED=1` they also get a "Demo profile" badge in Discover, People and Circles, and a note on their public page |
| Fake-provider gradient avatar | With `NEXT_PUBLIC_PLACEHOLDER_AVATARS=1` (local stack only) public pages say the picture is a placeholder, not AI-generated, and the avatar Studio shows the same notice |
| Synthetic pasted reply (`tools/demo/sample_reply.py`) | Each evidence line reads "Synthetic demo evidence. Not from a real AI conversation." The review screen shows evidence text. **Once statements are added to an identity nothing marks them**, so say it when demoing |
| Seeded statements | Created through "write your own", so they are shown as written by the user, never as AI discoveries |
| Real users | Never labelled: both flags are off by default, only the three fixed handles are ever marked, and a test keeps that list equal to the seed |

The flags are public build-time values, so rebuild the web app after changing them. Screenshots with the labels: `docs/kiro-usage/screenshots/final-qa/demo-*.png`. Confirmed on the running local build: the badge and note appear on `/u/mira_vale`, and a non-demo handle shows no label.

**Not done, by design:** the Studio does not label avatars as placeholders when the flag is off. A hosted deployment with a real OpenAI key should leave it off.

## 2. Seed and reset

Checked against the live local stack:

| Run | Result |
|---|---|
| Seed on a fresh database | Mira, Oren, Juniper created; each ends with the same counts of statements, cards, avatars, Circle memberships |
| Second run | "already exists, left unchanged"; counts identical |
| `--reset` | Each account deleted through the real account-deletion endpoint, then recreated; counts identical to the first run |
| Negative control | The smoke test fails when pointed at an unpublished handle |

Credentials: the repository holds no real credential. The only secret-shaped value is the **local-only** demo password `demo-passw0rd-untold` (in `tools/demo/seed.py` and the demo guide), used only with `--local`. A hosted seed refuses to run without `DEMO_PASSWORD` and reads the Supabase keys only from environment variables. A pattern scan of all tracked files outside the tests found no keys, tokens or private keys. The demo emails use the reserved `.example` domain. `--reset` can only delete an account whose password equals the demo password.

## 3. `.kiro/settings/mcp.json`

Inspected, not modified, not staged. It is 274 bytes:

```
command: uv
args: run --python 3.12 --project tools/untold-mcp python tools/untold-mcp/server.py
autoApprove: list_specs, next_task, read_spec, check_public_routes
```

- No absolute or machine-specific paths: every path is relative to the workspace root.
- No environment variables, keys, tokens or personal data.
- Assumes `uv` is on the PATH and Kiro starts the server with the workspace as its working directory. It will fail harmlessly for someone without `uv`.
- The four auto-approved tools are read-only.
- It is the only file under `.kiro/` that is untracked. It is not ignored. Committing it is your decision.

## 4. `.kiro` completeness

Everything under `.kiro/` is tracked except the file above: 49 tracked files, 36 spec files (12 specs × requirements, design, tasks), 6 steering documents, 3 hooks, 4 agents. No `.gitignore` rule matches any of them.

## 5. Consistency

- **License:** `LICENSE` is MIT, "The UNTOLD authors"; the README says MIT and notes the SIL OFL fonts, whose licence files are in `apps/web/src/fonts/`.
- **README, deployment guide and judge guide agree** on: the three demo handles, the migration order 0001 to 0013 without 0004, the env variables (now including the two demo flags, also in `.env.example`), the smoke-test command, the account-deletion phrase, and the statement that AI controls show a plain "not set up" notice without a key.
- **Known remaining mismatch, deliberately left:** `product.md` lists gamification as locked scope, but it is not built. The README does not claim it.

## 6. Final verification (after the labelling change)

| Check | Result |
|---|---|
| `pnpm typecheck`, `pnpm lint`, `pnpm format:check` | clean |
| `pnpm test` | web 308 passed (1 skipped), ui 44, card-renderer 37 |
| Ruff check and format check (163 files) | clean |
| Production build (`pnpm --filter web build`, with the demo flags on) | succeeded |
| `pnpm e2e` (Edge, flags off) | 29 passed |
| Smoke test on the local stack with the demo seed | all 11 checks passed (docs check skipped locally) |
| API tests (`pytest`) | **not rerun in this pass.** No API code changed since the last full run, which gave 1253 passed, 5 skipped |

## 7. Outstanding external verification and deployment tasks

Verification nobody has done:

1. Apply migrations 0001 to 0013 to a real Supabase project, then create the `untold_api` role with `authenticated` and `anon` grants. Confirm `GET /api/ready` returns 200.
2. Real sign-up and sign-in, including email confirmation and the redirect URL, with the real `@supabase/ssr` client.
3. RLS and the 22 `anon`/`authenticated` function grants under Supabase's real role setup.
4. The Auth admin `DELETE /auth/v1/admin/users/{id}` call, with the response shape and a 404 on repeat, against the real service. Then delete a real test account end to end.
5. Storage: the `avatar-drafts` bucket is private, an avatar uploads, deletes and is cleaned by the maintenance job.
6. OpenAI: `pytest -m live` for the text and image models, organization verification, and a real avatar and card wording.
7. Run `tools/demo/smoke.py` against the deployed URLs, without `--allow-docs`.

Deployment and submission tasks:

8. Host the API and the web app, set every variable from `docs/deployment.md`, schedule the picture-cleanup job.
9. Run the seed on the deployment with a `DEMO_PASSWORD` you choose; set `NEXT_PUBLIC_DEMO_SEEDED=1` and rebuild.
10. Decide on committing `.kiro/settings/mcp.json`; confirm the copyright line in `LICENSE`.
11. Create the GitHub repository, add the remote and push yourself.
12. Record the three-minute video, labelling seeded and synthetic content on screen.
13. Complete the Devpost form using the checklist in `docs/release/final-report.md`.

## Known limitations (unchanged)

No gamification; specs 02, 03, 04, 08, 11, 12 have unticked tasks; no CAPTCHA, per-IP limits or reporting; Discover reads every published profile per call; Safari, Firefox, screen readers and real devices untested; hooks and custom agents are configured but have no recorded run.
