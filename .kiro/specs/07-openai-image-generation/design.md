# 07 Design
## Verified provider documentation (fetched 2026-11-30, see `docs/kiro-usage/openai-model-verification.md`)
- Image generation guide (`developers.openai.com/api/docs/guides/image-generation`): `POST /v1/images/generations` with `model`, `prompt`, `size`, `quality`, `n`, `output_format`, `moderation`, `safety_identifier`; the Image API returns base64 in `data[0].b64_json`; `POST /v1/images/edits` takes `image[]` as multipart for image input. The guide names `gpt-image-2.5-sunburst` and `gpt-image-2.5-flare` (and a 2.6 generation). Quality values `low` to `max`, default `auto`. Sizes: `1024x1024`, `1536x1024`, `1024x1536` recommended. Errors: `error.code = "moderation_blocked"`; do not retry user errors or quota; retry rate-limit and server errors with backoff. Organization verification may be required.
- Structured outputs guide: `POST /v1/responses` with `text.format = {type: "json_schema", name, strict: true, schema}`; the text is in `output[].content[].text` (`output_text`).
- The guide's model names are examples that change. The code never hard-codes a model. `OPENAI_TEXT_MODEL` and `OPENAI_IMAGE_MODEL` come from the environment and are checked against `GET /v1/models` at runtime.
- **Not verified against a live key**: no `OPENAI_API_KEY` exists in this environment, so no real call was made. The adapter is tested against a fake HTTP transport shaped from the documentation. Spec-level claims about live behaviour wait for `pytest -m live`.
## Modules
```
services/api/app/
  imagegen/                 # the only module that talks to OpenAI (architecture rule 5)
    provider.py             # Protocols, result types, ProviderError (stable codes)
    openai_provider.py      # httpx adapter: models, structured text, image generate/edit; retry; no key in errors
    prompt.py               # avatar spec vocabularies and pure build_prompt
    photo.py                # photo validation, metadata stripping (Pillow)
    storage.py              # ImageStore Protocol + SupabaseImageStore (private bucket, service role)
    limits.py               # reservation under per-user lock; ceiling
    repository.py service.py routes.py schemas.py
    dependency.py           # get_ai(request): lazy, test-replaceable (app.state.ai)
  cards/
    ai.py                   # proposal payload, instruction, validator, accept/reject; calls imagegen only through its provider interface
    ai_repository.py ai_routes.py   # new tables, new routes under /api/cards/ai
```
`cards` owns proposals (they become cards). It receives a `TextProvider` from `imagegen.dependency`, never an HTTP client or key.
## Data (migration `0010_ai_expression.sql`)
- `card_proposals`: id, user_id, concept_key, attribute_ids uuid[], identity_revision, identity_hash, provider, model, request_id, instruction_version, payload_hash, content jsonb (full validated card content), content_hash, usage jsonb, status, card_id, decided_at, created_at. Content is immutable. Only `status`, `card_id`, `decided_at` may change, once. RLS owner-only.
- `card_revisions`: origin check adds `ai_proposed`, `ai_edited`; new nullable `provenance jsonb`. The guard trigger is recreated so provenance is immutable.
- `avatars`: id, user_id, status (`pending|succeeded|failed`), spec jsonb, prompt_hash, used_photo, consent_version, consent_at, provider, model, size, quality, request_id, usage jsonb, storage_path, mime, bytes, selected, error_code, created_at, finished_at. Unique partial index: one `selected` per user. Content-type and size checks. RLS owner-only.
- `ai_usage`: id, user_id, kind (`text|image`), outcome (`reserved|succeeded|failed|released`), model, created_at. No content. RLS owner-only select.
- `identity_erase()` is recreated to delete proposals, avatars rows and usage after cards. Storage objects are deleted by the service before the SQL call.
- Bucket `avatar-drafts` (private) is created only if `storage.buckets` exists.
All writes go through the request session (role `authenticated`, RLS). The background generation task opens its own session for the same user.
## Proposal flow
1. Preview: load active attributes by id for the caller; assign aliases `c1..cn` in rank order; build `payload = {instruction_version, claims:[{alias,label,value,kind,confidence}]}`; hash it.
2. Create: check the hash, reserve usage, call `TextProvider.propose(payload)`; the adapter builds the instruction text and a strict JSON schema (`proposals` 1..3, each `{title, statements:[{text, cites:[alias]}], art:{palette,motif,composition}}`).
3. Validate each proposal (functions in `cards/ai.py`, pure): shape, citations, grounding by word, sensitive/credential, assemble description (`Inferred: ` rule), build content with server-made claims and `ai` sources and run the same `engine.validate_content`.
4. Store the survivors; return survivors, rejected reason codes and the deterministic proposal for the same claims (engine `compose`) as the baseline.
## Grounding rule
Tokens: Unicode word characters with inner apostrophes, lowercased. Fold: remove `'s`, then a final `ies`→`y`, `es`, `s` when the word is longer than 3. A statement word passes if its fold is in the fold set of the cited claims' `label + value`, or its fold is in the function-word list (articles, prepositions, conjunctions, `be/have/do` forms, personal pronouns, `that/which/who`). Not function words, so they must come from the claim: `not`, `no`, `never`, `always`, `very`, `most`, `only`, `every`, numbers, and every noun, verb, adjective and adverb.
This is deliberately strict. It cannot prove meaning is preserved (a reordered sentence can change meaning), so the user reviews every proposal before it becomes a card, and the accepted card always shows its claims beside the text.
## Avatar flow
`POST /api/avatars/preview` and `POST /api/avatars` call the same `build_prompt`; the prompt hash binds them. `POST /api/avatars` (multipart for photo mode) validates consent and photo, takes the user lock, runs `limits.reserve` (counts, in-flight, ceiling, avatar limit) in one transaction, inserts the `pending` row, and returns 202. A `BackgroundTasks` job calls the provider, stores the object, and marks the row. A provider failure marks `failed` and releases the quota unless an image was produced. Reading `pending` rows older than 5 minutes marks them `failed/timed_out`.
## Failure code map
| Provider response | Code | HTTP in direct calls | Retried |
|---|---|---|---|
| connection error, timeout | `provider_unavailable`, `provider_timeout` | 502, 504 | yes (2) |
| 429 rate limit | `provider_rate_limited` | 503 | yes |
| 429 `insufficient_quota` | `provider_quota` | 503 | no |
| 5xx | `provider_unavailable` | 502 | yes |
| 400 with `moderation_blocked` | `moderation_blocked` | 422 | no |
| other 4xx | `provider_rejected` | 502 | no |
| 401, 403 | `provider_rejected` (server logs `auth`) | 502 | no |
| model not in `/v1/models` | `model_unavailable` | 503 | no |
| missing key or model | `not_configured` | 503 | no |
| bad body, bad image | `invalid_output` | 502 | no |
## Web
`apps/web/src/lib/api` gains the typed client calls. Pages: card page gets `AskTheMirror` (client component, steps), `app/app/studio/avatars` (gallery, creator, polling). Image bytes are served through a Next route handler that adds the user's token server-side and streams `GET /api/avatars/{id}/image`; the token never reaches the browser. Copy in `src/copy/haunted.ts`.
## Decisions
- Avatar prompts use no identity text, which replaces the older wording of this spec ("selected confirmed attributes"). Reason: the brief's rule that private attributes and raw payloads never reach image generation, and the product rule of least data.
- Images are served by the API, not by signed URL. Reason: no public URL ever exists; ownership is checked on every read.
- Generation is asynchronous so that progress, reloads and the in-flight limit are real. It runs in-process; a crash leaves a `pending` row that expires.
- Costs are recorded as tokens and size/quality; the code does not hard-code prices.

## Hardening (migration 0011)
- `ai_limits(kind, per_minute, per_hour, per_day, ceiling)`: authoritative, writable by the service role only, readable by users. Seeded with image 3 a minute, 5 an hour, 20 a day, ceiling 200; text 3 a minute, 20 an hour.
- `ai_usage`: users have column-limited SELECT only. `ai_usage_reserve(kind, model, per_minute, per_hour, per_day, ceiling)` returns `{ok, id, token}` or `{ok: false, reason, window, retry_after}`, under a per-user advisory lock, with the lower of table and caller for every limit. `ai_usage_finish(id, token, outcome)` works once, with the token, for the owner.
- `media_tombstones` (service role only, no foreign key so it outlives the account), an `after delete` trigger on `avatars`, and the functions `media_tombstones_ack`, `_pending` and `_failed`. `_pending` and `_failed` accept only the maintenance identity (the nil user id, which Auth never issues). Users may ack only their own paths.
- `identity_erase()` keeps `ai_usage`.
- `app/imagegen/maintenance.py` is the cleanup job. The API acks after its own successful object deletes.
- Environment limits (`AI_PER_MINUTE` and so on) can only make limits stricter than the table.