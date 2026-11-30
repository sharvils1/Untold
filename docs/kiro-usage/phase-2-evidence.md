# Evidence: extraction import and identity review

Environment: as in `phase-1-evidence.md` (Windows, Node 22, pnpm 10, uv, CPython 3.12, PostgreSQL 17 throwaway instance, Next.js 16.4.6, Playwright 1.65 with installed Edge).

## Verification level

| Area | Status |
|---|---|
| Parser, validation, chunk assembly, credential and sensitive filters, review decisions | Verified by unit, property and integration tests on real PostgreSQL 17 |
| RLS, grants, constraints, triggers of migrations 0003 and 0005 | Verified on PostgreSQL 17 **with the Supabase auth shim**. Not verified on real Supabase |
| Web import and review screens | Verified by component tests and Playwright (Edge) against the real API and Next.js build |
| Sign-in during E2E | **Supabase Auth test double** (`tests/e2e/fake_supabase_auth.py`), as before |
| "Assistant replies" in every test | **Test-authored JSON**. No real ChatGPT, Claude or Gemini output was captured. Spec 03 task 3.6 (real scrubbed fixtures) is still open |
| Real Supabase | Not verified. Live tests stay skipped |

## What was built

- Specs first: 03 (requirements 10-18, design, tasks 3.1/3.3/3.4/3.7), 05 (first slice 5.0), 12.
- Migrations: `0003_source_submissions.sql`, `0005_source_discoveries.sql` (0001 and 0002 unchanged).
- API: `POST /api/extraction/imports`, `GET /api/extraction/imports`, `GET /api/extraction/imports/{id}`, `PATCH /api/review/discoveries/{id}`. `GET /api/extraction/prompt` now records the issued id.
- Modules: `extraction` (parser, imports, repository), `review` (discoveries, decisions), `privacy` (credential detection), `identity` (validation, sensitive filter).
- Web: `/app/summon/[provider]/import`, `/app/review`, `/app/review/[extractionId]`, `DiscoveryCard`, `ChunkProgress`, `ImportPanel`.

## Results

| Command | Result |
|---|---|
| `cd services/api && REQUIRE_DB_TESTS=1 uv run pytest -q` | 613 passed, 2 skipped (live Supabase). Previous milestone: 430 |
| `pnpm test` | `apps/web` 95 passed, `packages/ui` 44 passed. Previous: 53 and 44 |
| `pnpm e2e` | 17 passed. Previous: 11 |
| `pnpm typecheck`, `pnpm lint`, `pnpm format:check`, `ruff check`, `ruff format --check` | clean |

## Defects found by testing

- **Parser:** a lone `{` in the prose before the JSON swallowed the whole document (found by the Hypothesis property "an embedded document is recovered"). Replaced the brace scanner with `raw_decode` attempts at each `{`, accepting only objects that look like a document so the fragments of a truncated reply are not mistaken for it. Regression tests added.
- **Server action:** validation `details` arrive as JSON-pointer strings from the import endpoint but as arrays from request validation. The first version assumed arrays and failed in E2E (`a.path.join is not a function`). Both are handled and unit-tested.
- **Retry UX:** an identical retry of the final part redirected to the review silently. It now shows "You already pasted this part".
- **QA screenshot** at 360 px first captured the loading state. The test now waits for the real heading before measuring overflow.

## Design decisions worth knowing

- Raw pasted text is **not stored**. The stored payload is the parsed document with sensitive attributes removed and defaults overridden, so "original payload" means original structure, minus what privacy rules forbid.
- `extraction_id` is issued and stored by the server, so imports are bound to the caller, the provider and an issued prompt (also enforced by a composite foreign key).
- A conflict is reported only when two parts of one extraction give the same attribute id different values. Cross-provider comparison is reconciliation (spec 04) and is not done.
- Visibility cannot be changed yet; every discovery is private.

## Known limitations

- The sensitive-category filter is keyword based. It misses paraphrases and can drop harmless text (for example "liberal arts"). Dropped attributes are reported by id only.
- The credential detector is pattern based and will miss unusual formats.
- Each visit to a prompt page issues and stores a new extraction id. There is no cleanup or cap yet.
- No delete for imports (task 3.8) and no wipe (5.5).
- Decisions have no history table (5.1) and edits keep only the original, not each revision.
- Concurrent decisions on one discovery are last-write-wins.
