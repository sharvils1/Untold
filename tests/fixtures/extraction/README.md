# Extraction fixtures
**None of the files in `valid/`, `invalid/` or `text/` is real provider output.** They were written by the test authors, including `chatgpt-single.json`, `claude-single.json` and `gemini-single.json`, whose names only say which `provider` value they declare. Their evidence text is "Synthetic evidence for tests."

Real, scrubbed fixtures (spec 03 task 3.6) go in `real/` only after a genuine reply was obtained from that provider and scrubbed as described in `docs/kiro-usage/phase-3-evidence.md`. `real/` does not exist yet because no real trial has been run.

Never commit a raw reply, personal identifiers, credentials, sensitive attributes or identifying project details.
