# Phase 7 evidence: AI expression and avatar studio (spec 07)

## What was verified, and what was not
| Claim | Status |
|---|---|
| OpenAI endpoints and request/response shapes (`/v1/models`, `/v1/responses` structured output, `/v1/images/generations`, `/v1/images/edits`, `b64_json`, error codes, retry advice) | Read from the OpenAI documentation on the day of the work. See `openai-model-verification.md`. |
| Supabase Storage endpoints used (`POST /object/{bucket}/{path}`, `GET /object/authenticated/{bucket}/{path}`, `DELETE /object/{bucket}` with `prefixes`, `POST /object/list/{bucket}`) | List, delete-many and authenticated-get read from the `supabase/storage` source. Create and delete-one are standard routes that were not re-read. |
| Any live call to OpenAI | **Not made.** No `OPENAI_API_KEY` exists here. `tests/integration/test_openai_live.py` (`pytest -m live`) is written and skips. |
| Any live call to Supabase Storage, migration 0010 on real Supabase | **Not made.** Migration 0010 ran on the local PostgreSQL with the Supabase shim only. The bucket statement was exercised against a stand-in `storage.buckets` table. |
| Image or wording quality | **Not assessed.** No model produced any output. |

Every provider and store in the tests is a fake (`tests/aiutil.py`, `httpx.MockTransport`). No document or test presents one as real.

## Model names
The documentation names `gpt-image-2.5-sunburst`, `gpt-image-2.5-flare` and a 2.6 generation; its structured-output examples use another text model name. Names differ between pages, so none is hard-coded. `OPENAI_TEXT_MODEL` and `OPENAI_IMAGE_MODEL` come from the environment and each is checked against `GET /v1/models` (cached 10 minutes) before first use.

## Migration
`database/migrations/0010_ai_expression.sql`: `card_proposals`, `avatars`, `ai_usage`; `card_revisions.provenance` and origins `ai_proposed`, `ai_edited`; recreated `card_revisions_guard()` and `identity_erase()`; `ai_image_usage_last_day()`; private bucket `avatar-drafts` where the storage schema exists.

## Tests
- Adapter on a fake transport: `tests/unit/test_ai_provider.py` (31).
- Storage client on a fake transport: `tests/unit/test_image_store.py`.
- Proposal validation and grounding: `tests/unit/test_card_proposals.py`, `tests/property/test_proposal_properties.py` (Hypothesis, 200 examples).
- Migration: `tests/integration/test_ai_migration.py` (13).
- Proposals API: `tests/integration/test_cards_ai_api.py` (40).
- Avatars API: `tests/integration/test_avatars_api.py` (55).
- Web: `ai-components.test.tsx` (36), `ai-pages.test.tsx` (12).
- Vocabulary contract: `tests/unit/test_avatar_vocab_contract.py`.

## Usage and cost assumptions
- Default limits per user: 3 attempts a minute, 5 images an hour, 20 images a day, 20 wording requests an hour, 12 stored avatars. Global ceiling 200 images a day (`AI_DAILY_IMAGE_CEILING`).
- The documentation lists image output at 30 US dollars per million tokens for the 2.5 and 2.6 models. Tokens per image depend on size and quality and were not measured. The code stores the provider's `usage` tokens on each avatar and proposal so the real cost can be computed. Upper bound per day is ceiling times the measured cost of one image at the configured size and quality (default `1024x1024`, `low`).
- Failed provider calls that produce nothing are released and do not count against the hour or day allowance.

## Limitations
- Generation runs in-process after the response. A server stop leaves a `pending` row that is reported failed after 5 minutes.
- Usage rows are enforced by the API. A user holding a valid token could change their own usage rows directly in the database (RLS is owner-only), so these limits are not a defence against the account owner bypassing the API.
- Grounding is word-level. It stops new facts, names, numbers, negations and intensifiers. It cannot prove that a reordered sentence keeps its meaning, so the user reviews every proposal.
- Photo avatars cannot be remade without choosing the photo again (photos are not kept).
- Objects under a user's prefix are not removed on account deletion; only on identity erase (needs the account-deletion flow).
- The visual and keyboard check at 360 and 1280 px (task 7.8) was not run in a real browser. Component tests assert roles, names and keyboard-reachable controls only.
- The older spec wording "prompt from selected confirmed attributes" was replaced: avatar prompts use closed choices only.
