# 07 OpenAI image generation (P1)

## Goal
Generate card artwork through the OpenAI Images API from a secure backend.

## Requirements
1. The backend SHALL call OpenAI Images only from `app/imagegen`, with the key from env.
2. BEFORE implementing, the team SHALL verify image model access via `GET /v1/models` with the real key and record the result in `docs/kiro-usage/openai-model-verification.md`. The configured `OPENAI_IMAGE_MODEL` SHALL be a model that call returned.
3. WHEN the user requests artwork THEN the system SHALL show the exact attributes and style that will be sent and require confirmation.
4. The prompt SHALL be built from user-selected confirmed attributes and a theme style preset. It SHALL NOT include name, email, raw pasted text or evidence.
5. The prompt SHALL instruct that the image contains no text.
6. The system SHALL store the result in the private storage bucket, record model, prompt hash and timestamp, and return a signed URL.
7. IF OpenAI returns an error, a content refusal, or times out THEN the system SHALL return a typed error, store nothing, and the UI SHALL show the real reason and keep the fallback card.
8. Rate limit: max 5 generations per user per hour and 20 per day (configurable), returned as 429 with retry info.
9. The system SHALL record cost-relevant metadata (model, size, quality) per generation.
10. The system SHALL NOT present a placeholder or stock image as generated output.

## Acceptance criteria
- Verification doc exists with a real `/v1/models` response summary (no key) before code merge.
- A live smoke test (`pytest -m live`) generated a real image; evidence recorded.
- With the key unset, the endpoint returns `{code:"image_generation_unavailable"}` and the UI shows the fallback honestly.
