# 07 AI expression and avatar studio (P1)
## Goal
Let the user ask a language model for card wording and an image model for an avatar, from inside Expression Studio, without giving up any of the guarantees of specs 05 and 06. The model proposes, the user decides. The deterministic engine and renderer stay the default and the fallback.
## Vocabulary
- **Provider**: the external service behind an adapter. The only provider in this spec is OpenAI, called only from `services/api/app/imagegen`.
- **Concept proposal**: a model-written card (title, description, art direction) for a set of canonical attributes the user selected. It is a proposal until the user accepts it.
- **Statement**: one sentence of a proposed description, with the aliases of the claims that support it. Aliases (`c1`, `c2`) are local to one request; they are not attribute ids.
- **Payload**: exactly what leaves the server for the provider. The user sees it before it is sent, and its hash binds the confirmation to it.
- **Avatar spec**: a choice of mode (`archetype`, `abstract`, `photo`), archetype, palette, motif and mood, all from closed vocabularies. It contains no identity text.
- **Avatar**: a user-owned generated image with an append-only record of what produced it. Private always in this spec.
- **Usage record**: one row per provider call attempt (kind, outcome, tokens, size, quality, model). It holds no prompt text and no identity content.
## Separation of concerns
| Concern | What it does | What it may read | What it may change |
|---|---|---|---|
| Concept generation (card concepts) | Chooses which claims belong together | Active canonical attributes, by deterministic engine | Nothing. This is spec 06 and is unchanged. AI does not choose concepts: the user selects attributes, or starts from an existing concept. |
| Card copy proposals | Writes title, description, art choice for selected claims | Only the attributes the user selected and confirmed in the preview | `card_proposals` (new rows). A card only on explicit accept. |
| Avatar art direction | Turns the avatar spec into a prompt | The closed-vocabulary spec only | Nothing. A pure function. |
| Image generation | Calls the image model | The built prompt, and a stylised-photo input only with consent | `avatars` rows and one private storage object |
| Storage and lifecycle | Keeps, serves, selects and deletes images | Own objects | `avatars` and storage objects |
| Consent and privacy | Preview, hash-bound confirmation, photo consent, no retention of photos | | |
| Provider configuration and failure | Config, model verification, retry, typed errors, limits | | `ai_usage` |
## Requirements
### A. Availability and fallback
1. `GET /api/ai/status` SHALL report, for the caller, whether card proposals and avatar generation are available, why not when they are not (`not_configured`, `model_unavailable`), the limits and the remaining quota. It SHALL NOT call the provider, and SHALL NOT include any key, key fragment, or model credential.
2. With no key, no model, or a provider outage, every spec 05 and 06 route SHALL behave exactly as before. The studio SHALL show existing cards, and SHALL NOT render a control for a feature that is unavailable; it SHALL say so in words.
3. Configuration is read from the environment only: `OPENAI_API_KEY`, `OPENAI_TEXT_MODEL`, `OPENAI_IMAGE_MODEL`, and optional limits. Each model name SHALL be checked against `GET /v1/models` before its first use in a process (cached for 10 minutes). A name the key cannot see is `model_unavailable` (503); the provider is not called for it.
4. The key SHALL be read only by the provider adapter. It SHALL NOT appear in any response, log line, error detail, exception message, usage record or stored row, and SHALL NOT be reachable from any `NEXT_PUBLIC_*` variable or from `apps/web`.
### B. Card copy proposals
5. `POST /api/cards/ai/preview` takes `attribute_ids` (1 to 8) and returns the payload: for each selected attribute its alias, label, value, kind and confidence, and the fixed instruction version. It requires every attribute to be **active** (`confirmed` or `edited`) and owned by the caller (404 `not_found` otherwise, 422 `claims_unavailable` for removed). The payload SHALL NOT contain attribute ids, category visibility, evidence, quotes, provider names, source text, email, name, or any other attribute.
6. `POST /api/cards/ai/proposals` SHALL require `expected_identity_revision` (409 `stale_identity`), `attribute_ids`, and `payload_hash` equal to the hash of the payload the server rebuilds now (409 `payload_changed` otherwise). It is the only call that sends data to the provider. It SHALL NOT run from any other route, hook, background job or page load.
7. The provider adapter SHALL request structured output and return up to 3 proposals. Everything the model returns is untrusted input to the validator.
8. A proposal SHALL be kept only if it passes all of these. Otherwise it SHALL be discarded and counted in `rejected` by reason code, never stored, and its text never logged.
   1. Shape: exactly the keys requested; no extra keys; art values from the closed vocabularies; lengths (title 60, description 240); one line; no control characters.
   2. Claims: the claim list is built by the server from the selected canonical attributes. The model cannot add, drop, relabel, re-word or re-score a claim. Kind, basis and confidence are copied from the canonical attribute.
   3. Support: each statement cites 1 or more aliases from this request. A citation that is not in the request is `unknown_citation`.
   4. Grounding: every word of every statement, other than words on a fixed list of function words, SHALL occur in the label or value of a claim that statement cites (light plural and possessive folding only). The title SHALL be grounded in the union of the selected claims. A word that is not supported (a new fact, number, name, place, trait, quantity, negation or intensifier) is `unsupported_claim`. Negations and intensifiers are not function words.
   5. Inferred marking: a statement citing an inferred claim SHALL be prefixed `Inferred: ` by the server, once. A card whose claims are all inferred has a description that begins `Inferred:`.
   6. Safety: the text passes the same credential and sensitive-category checks as identity text.
9. Proposals SHALL preserve claim kind and confidence on the card. An inferred claim is shown as inferred everywhere (art, description, API, studio), exactly as in spec 06 requirement 4.
10. Accepted proposal text SHALL be marked `ai` (`title_source`, `description_source`, `art.source`). It is shown as "Written by the mirror". Text the user edits in the accept request is marked `user`. The stored-content validator SHALL re-check every `ai` field for grounding against the card's claims on every write.
11. A proposal SHALL be stored (immutable content; status `proposed`, `accepted` or `rejected`) with: provider, model, request id returned by the provider, instruction version, payload hash, identity revision and hash, token usage, and creation time. It holds no prompt text beyond the payload, which is reconstructible from the claims.
12. `POST /api/cards/ai/proposals/{id}/accept` SHALL create a card (or a new revision of the card that already exists for the same concept) with origin `ai_proposed` (or `ai_edited` when the user changed text). It requires the identity lock, that every claim still equals its canonical attribute (409 `stale_proposal` if not), `expected_version` when a card exists (409 `stale_card`), and respects the card limit. The revision records `provenance`: `{proposal_id, provider, model, request_id, instruction_version, payload_hash}`. It SHALL NOT change any identity table.
13. `POST /api/cards/ai/proposals/{id}/reject` SHALL set status `rejected`. Neither accept nor reject is repeatable (409 `proposal_decided`).
14. The user SHALL be able to edit before accepting (title, description) and after accepting (spec 06 edit). Regenerating a card whose text is `ai` SHALL re-derive that text with the engine (an AI proposal is not reproducible) and say so.
15. Another user's proposal is 404 on every route.
### C. Avatar art direction
16. An avatar spec SHALL be: `mode` (`archetype`, `abstract`, `photo`), `archetype` (closed list), `palette`, `motif` (the card vocabularies), `mood` (closed list). `build_prompt(spec)` SHALL be pure and deterministic, and SHALL be built from the closed values only. The studio MAY preselect palette and motif from a card's art direction; the server receives only the chosen values.
17. The prompt SHALL instruct that the image has no text, letters, logos or watermark, and shows one stylised figure or symbol, not a likeness of a real named person.
18. A free-text field SHALL NOT exist in an avatar request.
### D. Image generation
19. `POST /api/avatars/preview` SHALL return the exact prompt, the model, size, quality, whether a photo is sent, and the quota. It calls no provider.
20. `POST /api/avatars` SHALL require `prompt_hash` equal to the hash of the prompt the server builds now (409 `payload_changed`), and starts one generation. It returns 202 with an avatar in status `pending`. The work runs after the response and the client polls `GET /api/avatars/{id}`. Nothing generates on page load, on identity change, or without this call.
21. Generation uses `POST /v1/images/generations` (`archetype`, `abstract`) or `POST /v1/images/edits` (`photo`) with `n=1`, a fixed size and quality from configuration, and `b64_json` output, and the configured `OPENAI_IMAGE_MODEL`. The adapter sends a hashed `safety_identifier`, never the user id, email or name.
22. **Photo mode**: requires `photo_consent=true` and `consent_version` equal to the current consent text version (422 `consent_required`). The photo is read in memory, checked by content (PNG, JPEG, WebP only, up to 4 MB, 64 to 4096 px a side), re-encoded to PNG with all metadata dropped (including location), limited to 1024 px a side, sent to the provider and then discarded. The photo SHALL NOT be written to disk, storage or the database, and SHALL NOT be logged. The avatar row records only `used_photo=true`, the consent version and time.
23. The prompt, the archetype and every other field SHALL NOT use private identity attributes, evidence, raw extraction payloads, name, email or any identity text. A test SHALL prove the prompt and request body contain none of a user's identity text.
24. At most 1 generation per user is `pending` (409 `generation_in_progress`). A `pending` row older than 5 minutes is reported `failed` (`timed_out`) and stops counting.
25. **Limits** (configurable): at most 3 attempts per user per rolling minute (429 `rate_limited` with `Retry-After`), 5 per rolling hour and 20 per rolling day that count when reserved and are released when the provider failed without producing an image, and 12 stored avatars per user (409 `avatar_limit`). A global ceiling `AI_DAILY_IMAGE_CEILING` (default 200) across users SHALL stop all generation (503 `capacity_reached`). Reservation SHALL be atomic with the identity-independent per-user lock, so concurrent requests cannot exceed a limit.
26. **Failure**: the adapter SHALL retry only transient failures (connection error, timeout, 429, 5xx) at most 2 times with backoff, honouring `Retry-After` up to 20 seconds. It SHALL NOT retry 4xx errors, quota exhaustion, moderation blocks or user errors. A failure SHALL leave an avatar row `failed` with a stable code (`provider_unavailable`, `provider_timeout`, `provider_rate_limited`, `provider_quota`, `moderation_blocked`, `provider_rejected`, `invalid_output`, `storage_failed`) and a fixed message. It SHALL store no image and show no placeholder or stock image as output.
27. The returned image SHALL be decoded from base64, checked to be a PNG, JPEG or WebP of at most 10 MB, and rejected as `invalid_output` otherwise.
### E. Storage and lifecycle
28. Images SHALL be stored in a **private** Supabase Storage bucket `avatar-drafts` at `{user_id}/{avatar_id}.{ext}`, written by the backend with the service role key. No public URL exists. The owner reads the image only through `GET /api/avatars/{id}/image`, which checks ownership and returns `Cache-Control: private, no-store`.
29. `POST /api/avatars/{id}/select` SHALL make one succeeded avatar the user's selected avatar (at most one; selecting another clears the first). `POST /api/avatars/{id}/regenerate` SHALL start a new generation with the same spec and a fresh preview and hash requirement. `DELETE /api/avatars/{id}` SHALL delete the storage object and then the row; if the object cannot be deleted the row stays and the call fails with 502 `storage_failed`, so the user can retry.
30. Erasing the identity SHALL also delete every avatar object and row, every proposal, and every usage record of the user. Storage objects are deleted first; if that fails, the erase stops with an error and nothing else is deleted. Account deletion cascades the rows; the objects under the user's prefix SHALL be removed by the same service function when the account deletion flow is built (documented limitation until then).
31. Avatars and proposals SHALL be `private`. Nothing here makes anything public, shares a link, or exposes anything to another user. Spec 09 and 11 SHALL build any public avatar from a new, explicit publish step.
### F. Studio
32. Expression Studio SHALL show: an "Ask the mirror for wording" flow on a card page (select claims, see the exact payload, confirm, wait, review proposals side by side with the deterministic card, edit, accept or reject) and an Avatars page (spec, exact prompt preview, photo consent, progress, result, select, regenerate, delete).
33. The studio SHALL show progress while pending (elapsed time and what is happening), a real error and a retry for every failure code, the remaining quota, and SHALL keep existing cards usable throughout. A control for an unavailable feature SHALL NOT render.
34. Every control SHALL work by keyboard, have a visible focus ring and accessible name, honour `prefers-reduced-motion`, and not rely on colour alone. The Haunted Mirror design tokens and copy file are used; no hard-coded colours.
### G. Privacy and logging
35. No log line SHALL contain a prompt, model output, proposal text, claim text, image bytes, photo bytes, file name or key. Logs carry ids, event names, outcome codes and durations.
36. Request bodies of `/api/cards/ai/*` and `/api/avatars*` SHALL NOT be logged.
37. The provider is told only what the payload says. The system SHALL NOT send an attribute that is not in the confirmed payload.
## Acceptance criteria
- **Adapter**: tests against a recorded-shape fake HTTP transport cover success, schema refusal, 400, 401, 429 with Retry-After, 5xx then success, timeout, quota, moderation block, bad base64, wrong image type, and model not listed by `/v1/models`. Retries are counted. The key never appears in any output.
- **Unsupported claims**: a proposal with a new fact, number, name, negation, intensifier, unknown citation or sensitive word is rejected. Property test: every word of a kept proposal is a function word or occurs in a cited claim.
- **Privacy**: prompts and request bodies contain no identity text, id, name, email or evidence. A private attribute that was not selected never appears in a payload. No identity table changes after any AI call.
- **Ownership**: another user's proposal, avatar, image and select/delete are 404; RLS is tested on the new tables.
- **Limits**: minute, hour, day, ceiling and in-flight limits hold under concurrent requests; a provider failure releases the day quota; a stale `pending` expires.
- **Lifecycle**: generate, select (exclusive), regenerate, delete (object first), erase (objects and rows), delete failure keeps the row.
- **Frontend**: component and page tests for every state: unavailable, preview, pending, error with retry, proposal review, accept, reject, avatar select and delete; accessibility roles and keyboard.
- **Honesty**: no test or document presents a fake provider as a real call. Live behaviour is claimed only if `pytest -m live` was run with a real key.
- Full regression passes.
## Out of scope
Public profiles and social feeds, publishing an avatar or card, autonomous agents, changing the canonical identity from any AI output, other AI providers, streaming and partial images, background workers beyond one in-process task per generation, moderation tooling beyond the provider's, billing, and storing user photos.
