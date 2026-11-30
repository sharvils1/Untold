# Evidence: real provider trials and import deletion (spec 03 tasks 3.6 and 3.8)
Environment: as in `phase-2-evidence.md`. Base commit `5c1945a`.

## Verification level
| Area | Status |
|---|---|
| Real ChatGPT, Claude and Gemini trials (task 3.6) | **Not performed. 0 of 3 providers tested.** See below |
| Import deletion: API, migration `0006`, RLS | Verified on PostgreSQL 17 with the Supabase auth shim. **Not verified on real Supabase** |
| Deletion UI | Component tests and Playwright (Edge) against the real API and Next.js build, with the Supabase Auth test double |
| Fixtures in `tests/fixtures/extraction/valid` | **Test-authored.** None is real provider output, whatever its file name says. See `tests/fixtures/extraction/README.md` |

## Phase A: real provider trials
**Result: blocked. No fixtures were added and task 3.6 stays open.**

The agent that did this work has no ChatGPT, Claude or Gemini session, so it could not obtain a genuine assistant reply. It did not substitute hand-written JSON, and it did not paste the user's generated prompt (which contains their profile) into any other tool. Only the user can run the trials, because the prompt holds their own profile data and the reply comes from their own accounts.

| Provider | Genuine reply obtained | Single part | Chunked | Validation outcome | Status |
|---|---|---|---|---|---|
| ChatGPT | no | not run | not run | none | incomplete |
| Claude | no | not run | not run | none | incomplete |
| Gemini | no | not run | not run | none | incomplete |

### Protocol for the user (about 20 minutes per provider)
1. Sign in locally, open `/app/summon/<provider>`, copy the prompt. Use a throwaway or low-stakes account if you prefer.
2. Paste it into that provider's own chat. Save the reply untouched to a file **outside the repo** (for example `~/untold-trials/<provider>-raw.txt`). Never commit it.
3. Import it at `/app/summon/<provider>/import`. Record: parsed or not, error codes and JSON paths, dropped sensitive attributes, `defaults_overridden`, basis split (explicit/inferred/mixed).
4. Repeat once with a prompt that makes the provider split the reply into parts, and once on an account with little history, to see how it reports missing information.
5. Scrub a copy: replace names, handles, employers, places, project names, URLs and quotes with neutral wording; delete any attribute in a sensitive category; set `extraction_id` to `{{EXTRACTION_ID}}`; re-run it through the validator. Save as `tests/fixtures/extraction/real/<provider>-<n>.json` with a header entry in the fixtures README (date, provider, model name as shown by the provider, what was scrubbed).
6. Add parser and validation tests for the scrubbed files, record failures and prompt weaknesses in this table, then tick 3.6.

Acceptance (spec 03): at least two providers, scrubbed, committed, parsing correctly.

## Phase B: deletion semantics
- **Hard delete.** `DELETE /api/extraction/imports/{extraction_id}` removes the `extraction_requests` row; foreign keys cascade to `source_submissions` and `discoveries` in the same statement and transaction. No tombstone.
- **Migration `0006_extraction_deletion.sql`:** `grant delete` on `extraction_requests` to `authenticated`, plus an owner-only delete policy. No DELETE on `source_submissions` or `discoveries`, so no orphaned request and no partial import.
- **Responses:** 200 with counts only. Unknown, another user's and already deleted ids are all 404 `not_found`, so existence is not revealed. Repeat delete is 404.
- **After deletion:** gone from the list, the detail page and API, and the decision endpoint. The id is dead: re-pasting the old reply gives `unknown_extraction`, so a deleted import cannot reappear without a fresh prompt.
- **Rejected is not deleted:** a rejected discovery stays in its import with provenance and can be restored. A deleted import is gone entirely.
- **Logging:** the delete path logs nothing about content (tested with debug logging on).
- **UI:** "Delete this import" on each list card and on the review page. Two steps, states what is lost, Enter confirms, Escape cancels, focus returns to the opener, no overflow at 360 px.
- Existing test updated: migration test no longer asserts that `authenticated` cannot delete `extraction_requests` (it can now, for its own rows). Deleting single chunks or discoveries is still refused.

## Phase C: results
| Command | Result |
|---|---|
| `cd services/api && uv run pytest -q` | 625 passed, 2 skipped (live Supabase). Previous: 613 |
| `pnpm test` | `apps/web` 103 passed, `packages/ui` 44 passed. Previous: 95 and 44 |
| `pnpm e2e` | 19 passed. Previous: 17 |
| `pnpm typecheck`, `pnpm lint`, `pnpm format:check`, `ruff check`, `ruff format --check` | clean |

Note: the first full `pnpm e2e` run after the new tests failed 14 tests at sign-up, including long-standing ones. Re-running the new file alone and then the full suite passed all tests. The first run followed an interrupted earlier Playwright invocation; the cause was not investigated further, so treat it as an unexplained flake.

Verified by tests: responsive layout at 360 px (no horizontal overflow on the delete confirmation), keyboard-only delete in E2E, rejected discoveries survive while a deleted import vanishes, provenance and evidence intact for every surviving discovery.

## Known limitations
- Task 3.6 is open. The parser and prompts have only been exercised against test-authored JSON.
- Deletion is verified on the Supabase shim, not on real Supabase.
- No undo and no trash for deleted imports, by design.
