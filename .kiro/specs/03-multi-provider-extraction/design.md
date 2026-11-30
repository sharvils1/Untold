# 03 Design

## API
| Method | Path | Notes |
|---|---|---|
| GET | `/api/extraction/providers` | provider catalog `{id, label, summary}` (chatgpt, claude, gemini, generic_json) |
| GET | `/api/extraction/prompt?provider=chatgpt` | requires an onboarded profile (409 `onboarding_required` otherwise). Returns `{provider, provider_label, extraction_id, schema_version, issued_at, prompt, includes}`. `extraction_id` is a fresh UUID per request and is stateless until task 3.3 stores it with the submission. `includes` lists which profile fields were placed in the prompt so the UI can show them |
| POST | `/api/extraction/submissions` | body `{provider, raw_text}`; returns `{submission_id, attributes_valid, rejected[], warnings[]}` |
| GET | `/api/extraction/submissions` | own submissions (no raw text) |
| DELETE | `/api/extraction/submissions/{id}` | owner only |

## Parsing (`app/extraction/parser.py`)
`extract_json(text) -> dict | ParseError`: try whole text; else fenced blocks; else first balanced `{...}` span found by a brace scanner that respects strings. Take the first candidate that parses as an object with `attributes`.

## Prompt (`app/extraction/prompts/`)
One base template plus a per-provider preamble (e.g. memory/"what you know about me" phrasing). The template embeds the schema (abridged), states: use only what you actually know about me from our conversations, say nothing if unsure, include evidence, no sensitive categories, output JSON only. Prompt version stored with submissions.

## Milestone 2 additions
| Method | Path | Notes |
|---|---|---|
| POST | `/api/extraction/imports` | `{provider, text}`. 201 `imported`, 200 `already_imported`. Parses with `extract_json`, validates against `identity.schema.json` v1.0 plus cross-field rules, scans for secrets, drops sensitive attributes, stores one `source_submissions` row and its `discoveries` in one transaction |
| GET | `/api/extraction/imports` | the caller's imports grouped by extraction with chunk status |
| GET | `/api/extraction/imports/{extraction_id}` | one extraction: status, discoveries, unknowns, conflicts. 404 when not the caller's |
| DELETE | `/api/extraction/imports/{extraction_id}` | owner only. 200 `{extraction_id, submissions_deleted, discoveries_deleted}` (counts, never content). Another user's id, an unknown id and an already deleted id are all 404 `not_found` |
Modules: `extraction` owns parsing, validation, chunk assembly and submissions. `review` (spec 05 first slice) owns `discoveries` and user decisions; extraction calls `review.service` inside the same transaction.
## Deletion (milestone 3, migration `0006_extraction_deletion.sql`)
**Hard deletion.** `DELETE FROM extraction_requests WHERE id = $1` (row-level security: owner only) cascades through the existing foreign keys to `source_submissions` and then `discoveries` in one statement and one transaction. No tombstone is kept, so no pasted content, evidence, edit or decision survives. `authenticated` gets DELETE only on `extraction_requests`; it still cannot delete a single chunk or discovery, so a request can never be left behind without its children and chunks can never be removed from a live extraction. Because the request row is gone, the `extraction_id` is dead: pasting an old reply for it returns `unknown_extraction`. An issued prompt that was never imported is also deletable by its id. Deleting is distinct from rejecting: a rejected discovery stays in its import, keeps provenance and can be restored; a deleted import disappears from the list, the detail URL and the decision endpoint. The delete path logs nothing about content (the API has no request-body logging).
Migrations: `0003_source_submissions.sql` (`extraction_requests`, `source_submissions`), `0005_source_discoveries.sql` (`discoveries`). Both owner-only RLS, no UPDATE on submissions.
Idempotency key: `(user_id, extraction_id, chunk_index)` unique plus a SHA-256 of the canonical parsed document. Same hash returns `already_imported`; different hash is `chunk_conflict`.
A conflict is reported only when two discoveries of one extraction share an attribute id and differ in value (both evidence lists shown). Comparing providers is reconciliation (spec 04) and is not done here.
## Data (`0003_source_submissions.sql`, original sketch)
`source_submissions(id, user_id, provider, raw_text, document jsonb, prompt_version, created_at, unique(user_id, provider))`. RLS owner-only.

## Testing
- Unit: parser on fenced / prose / nested braces / strings containing braces / trailing commas (rejected, not repaired).
- Property: `extract_json(any_text)` returns a value or `ParseError`, never raises; for any valid document embedded in random prose, extraction recovers an equal document.
- Integration: submit, replace, delete, 100 KB limit, cross-user access returns 404.
