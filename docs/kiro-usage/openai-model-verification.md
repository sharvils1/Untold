# OpenAI image model verification

**Status: NOT DONE. Blocked: `OPENAI_API_KEY` is not set in this environment.**

Required before implementing spec 07:
1. Set `OPENAI_API_KEY` in the git-ignored `.env`.
2. Call `GET https://api.openai.com/v1/models` and record which image-capable models the key can see.
3. Make one minimal image generation request against the chosen model.
4. Record below: date, model ids returned (image-related only), chosen `OPENAI_IMAGE_MODEL`, request outcome. Never record the key.

| Date | Models visible | Chosen model | Generation test result |
|---|---|---|---|
| (pending) | | | |
