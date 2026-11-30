# 07 Design

- `app/imagegen/client.py`: `ImageClient` protocol with `OpenAIImageClient` (official `openai` SDK) and `FakeImageClient` for tests only (never wired in production config).
- `app/imagegen/prompt.py`: `build_prompt(attributes, style) -> (prompt, disclosure)`. `disclosure` is the human-readable list shown to the user. Style presets: `haunted_portrait`, `abstract_sigil`, `misty_landscape`.
- Flow: `POST /api/imagegen/preview` returns disclosure; `POST /api/imagegen/generate {preview_token}` runs the call (preview token binds the confirmed content, prevents sending different data than shown).
- Data (`0007_generated_assets.sql`): `generated_assets(id, user_id, storage_path, model, size, quality, prompt_hash, created_at)`; `imagegen_usage(user_id, created_at)` for rate limits.
- Config: `OPENAI_IMAGE_MODEL`, size and quality defaults. Model chosen only after verification.
- Timeouts: 60 s; one retry on 5xx; none on 4xx.
- Errors map to `image_generation_unavailable | refused | rate_limited | upstream_error`.

## Testing
- Unit: prompt contains only allowed fields; disclosure matches prompt content.
- Property: for any attributes (including strings resembling emails/names), prompt never includes evidence text, email, or raw submissions; max length respected.
- Integration with `FakeImageClient`: success, refusal, timeout, rate limit, key missing.
- Live (opt-in, `-m live`): one real generation, evidence recorded.
