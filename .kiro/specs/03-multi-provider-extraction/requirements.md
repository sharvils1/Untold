# 03 Multi-provider extraction (P0)

## Goal
The user copies a structured prompt into any AI assistant they use, then pastes the answer back. Several providers (ChatGPT, Claude, Gemini, Other) are supported per user.

## Requirements
1. WHEN the user chooses a provider THEN the system SHALL show a copyable extraction prompt that asks for a single JSON document matching the identity schema, and forbids sensitive categories.
2. WHEN the user pastes provider output and submits THEN the API SHALL extract the JSON (tolerating Markdown code fences and surrounding prose), validate it per spec 02, and store it as a `source_submission` owned by the user.
3. IF the output contains no parseable JSON THEN the system SHALL return `{code:"no_json_found"}` and the UI SHALL tell the user what to retry, without storing anything.
4. IF validation fails THEN the system SHALL return errors with paths. The UI SHALL show them in plain language.
5. IF validation partly succeeds (some attributes invalid) THEN the system SHALL keep valid attributes, list the rejected ones, and ask the user to confirm continuing.
6. The user SHALL be able to submit from 1 to 5 providers, one submission per provider at a time; resubmitting replaces that provider's previous submission after confirmation.
7. The system SHALL store the validated structured payload privately (owner-only) and SHALL NOT include it in any public view or OpenAI request. Decision (milestone 2): the raw pasted text is NOT stored (it may hold prose, secrets or content outside the schema); only the parsed document is, after sensitive attributes are dropped and defaults overridden.
8. Paste size SHALL be limited to 100 KB.
9. The system SHALL NOT call any non-OpenAI AI provider and SHALL NOT invent an extraction result when none is supplied.

## Acceptance criteria
- Fixtures from at least two real providers (captured manually, committed with personal data removed) parse correctly.
- Fenced, unfenced, and prose-wrapped JSON all parse.
- Oversized and non-JSON input produce typed errors, never a 500.
- Property: arbitrary text input never raises an unhandled exception.
## Import and chunking (milestone 2)
10. `extraction_id` SHALL be issued by the server with the prompt and stored (`extraction_requests`, owner-only, with provider). An import whose `source.extraction_id` was not issued to the caller for the selected provider SHALL fail with `unknown_extraction`.
11. `source.provider` SHALL equal the provider the user selected and the provider of the issued prompt, and every evidence `provider` SHALL equal it (`provider_mismatch`).
12. Chunks: `source.chunk` absent means 1 of 1. `1 <= index <= total <= 10`. All chunks of one extraction SHALL declare the same `total` (`chunk_total_mismatch`). Chunks MAY arrive in any order. The extraction is `complete` only when every index 1..total has been imported; otherwise the API and UI SHALL say which chunks are missing. At most 60 attributes in total per extraction.
13. Idempotency: re-sending a chunk with identical content SHALL return `already_imported` and create nothing. Re-sending a chunk index with different content SHALL fail with 409 `chunk_conflict` and change nothing (no silent replace).
14. Pasted text containing something that looks like a credential (API keys, JWTs, private keys, `password=` style pairs) SHALL be rejected with `secret_detected` and stored nowhere. Neither the text nor the matched value is echoed or logged.
15. Attributes in sensitive categories (best-effort keyword filter, privacy rule 7) SHALL be dropped before storage and reported by id only. Input claiming a status other than `proposed` or a visibility other than `private` SHALL be overridden and reported.
16. Limits: body 256 KB, pasted text 100,000 characters, JSON nesting depth 8, schema item limits (spec 02).
17. Classification: an attribute is `explicit` when all its evidence is `quote` or `observation`, `inferred` when all is `inference`, `mixed` otherwise. Inferred and mixed attributes SHALL never be shown as confirmed facts until the user confirms them.
18. Unimported or unparseable input SHALL return typed errors with JSON paths and plain messages, never stack traces or echoed input values.## Deletion (milestone 3)
19. The owner SHALL be able to delete an import (an extraction with all its chunks and discoveries). Deletion is permanent (hard delete): the extraction request, its source submissions and its discoveries are removed together, including the user's confirmations, edits and rejections.
20. A user other than the owner SHALL get 404 `not_found`, identical to the response for an unknown id. Deleting twice returns 404 the second time and changes nothing.
21. A deleted import SHALL NOT appear in the import list, the review page, the import detail API or the decision API, and its `extraction_id` SHALL NOT accept further pastes (`unknown_extraction`).
22. The UI SHALL ask for confirmation before deleting, state what is lost, and be operable by keyboard (Enter to confirm, Escape to cancel).
23. Deleting SHALL NOT log or return the deleted content.