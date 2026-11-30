# OpenAI model and API verification
**Status (2026-11-30): documentation verified. Live verification NOT done: OPENAI_API_KEY is not set in this environment, so no request to OpenAI has been made.**
## Documentation checked (2026-11-30)
Sources: developers.openai.com/api/docs/guides/image-generation and .../guides/structured-outputs.
| Item | What the documentation says |
|---|---|
| Image generation | POST /v1/images/generations: model, prompt, size, quality, 
, output_format, moderation, safety_identifier. Response data[0].b64_json (base64). |
| Image edit (photo input) | POST /v1/images/edits, multipart, image[] plus prompt. |
| Models named | gpt-image-2.5-sunburst, gpt-image-2.5-flare; a 2.6 generation is also described. Names change between doc versions, so the code takes the name from OPENAI_IMAGE_MODEL. |
| Size / quality | Sizes 1024x1024, 1536x1024, 1024x1536 (custom sizes allowed). Quality low, medium, high, xhigh, max, uto. |
| Cost | Image output \ per million tokens for 2.5 and 2.6; the response usage reports tokens. Per-image cost depends on size and quality; the code stores tokens, not prices. |
| Errors | error.code = "moderation_blocked". Retry rate-limit and server errors with backoff. Do not retry quota errors or user errors. |
| Latency | Complex prompts may take up to 2 minutes. |
| Access | Organization verification may be required before GPT Image models work. |
| Structured text | POST /v1/responses, 	ext.format = {type:"json_schema", name, strict:true, schema}. |
## Still required before any live claim
(Exact steps with commands: `docs/development/ai-operations.md`, section "Live verification".)
1. Set OPENAI_API_KEY, OPENAI_TEXT_MODEL, OPENAI_IMAGE_MODEL in the git-ignored .env.
2. Run uv run pytest -m live from services/api (it lists GET /v1/models, makes one structured text call and one low-quality image call, and prints no key).
3. Record the date, model ids that were visible, the chosen models and the outcome in the table below. Never record the key.
| Date | Models visible | Chosen text / image model | Live test result |
|---|---|---|---|
| (pending) | | | |
