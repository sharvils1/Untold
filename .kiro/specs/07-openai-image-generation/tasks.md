# 07 Tasks

- [ ] 7.0 **Blocker first:** with a real `OPENAI_API_KEY`, call `GET /v1/models`, list image-capable models, record in `docs/kiro-usage/openai-model-verification.md`, set `OPENAI_IMAGE_MODEL`. Tests: n/a (evidence doc).
- [ ] 7.1 `build_prompt` + disclosure. Tests: unit + property.
- [ ] 7.2 `ImageClient` protocol, OpenAI implementation, fake. Tests: integration with fake.
- [ ] 7.3 Preview/generate endpoints with preview token, rate limits, storage. Tests: integration.
- [ ] 7.4 Web: disclosure dialog, progress, honest error and fallback. Tests: component + E2E with fake backend flag in test env only.
- [ ] 7.5 Live smoke test and recorded evidence. Tests: `pytest -m live`.
