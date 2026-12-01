# AI operations (spec 07)

## Configuration
Backend `.env` only. Never `NEXT_PUBLIC_*`. See `.env.example`.

| Variable | Meaning |
|---|---|
| `OPENAI_API_KEY` | Key. Read only by `app/imagegen/openai_provider.py`. Blank means AI features are off. |
| `OPENAI_TEXT_MODEL`, `OPENAI_IMAGE_MODEL` | Model names, taken from the environment, never hard-coded. Each is checked against `GET /v1/models` before first use in a process (cached 10 minutes). A blank name switches that feature off. |
| `AI_PER_MINUTE`, `AI_PER_HOUR`, `AI_PER_DAY`, `AI_TEXT_PER_HOUR`, `AI_DAILY_IMAGE_CEILING` | Can only make the limits stricter than `public.ai_limits`. |
| `AI_IMAGE_SIZE`, `AI_IMAGE_QUALITY`, `AI_TEXT_TIMEOUT`, `AI_IMAGE_TIMEOUT`, `OPENAI_BASE_URL` | Request settings. The base URL must be https (http only for localhost). |

A missing or invalid value switches the AI features off (`not_configured`) and logs the variable names. It never stops the API.

## Changing the real limits
Limits live in `public.ai_limits`. Only the service role can write it:

    update public.ai_limits set per_day = 40 where kind = 'image';

## Private media cleanup
Every deleted avatar row leaves a tombstone until its storage object is confirmed deleted. Run this on a schedule (for example every 10 minutes) with the API's environment:

    cd services/api && uv run python -m app.imagegen.maintenance

It prints `deleted=N failed=N remaining=N` (counts only) and exits 1 while anything remains. Alert on exit code 1. Safe to repeat.

## Account deletion

Users delete their account at `/app/account` (`POST /api/account/delete`, typed confirmation). The API deletes the user's stored pictures first, then erases the identity, then deletes the Supabase Auth user with the service role key (`app/account/admin.py`, the only caller of the Auth admin API). Foreign keys remove every remaining row. If storage was unreachable for an object, its tombstone stays until the maintenance job confirms the object is gone. Every step is safe to repeat. Identity erase (`/api/identity/erase`) is a different, smaller action: it keeps the account.

## Live verification (needs a real key; not done yet)
1. In the git-ignored `.env` set `OPENAI_API_KEY`, `OPENAI_TEXT_MODEL`, `OPENAI_IMAGE_MODEL`. Use model names visible to your key.
2. `cd services/api && uv run pytest -m live -s ../../tests/integration/test_openai_live.py`. It lists `GET /v1/models`, makes one structured text call and one low-quality image call. It prints token usage and never the key.
3. Open `docs/kiro-usage/openai-model-verification.md` and record the date, the model ids that were visible, the chosen models and the result. Never record the key.
4. Organization verification may be required before GPT Image models respond. A `provider_rejected` result with a valid key usually means this.
5. For Supabase Storage: set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`, apply migration 0010 and 0011, confirm the `avatar-drafts` bucket is private, then make and delete one avatar through the app and run the maintenance job.
