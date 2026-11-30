# 03 Design

## API
| Method | Path | Notes |
|---|---|---|
| GET | `/api/extraction/providers` | provider catalog `{id, label, summary}` (chatgpt, claude, gemini, generic_json) |
| GET | `/api/extraction/prompt?provider=chatgpt` | requires an onboarded profile (409 `onboarding_required` otherwise). Returns `{provider, provider_label, extraction_id, schema_version, issued_at, prompt, includes}`. `extraction_id` is a fresh UUID per request and is stateless until task 3.3 stores it with the submission. `includes` lists which profile fields were placed in the prompt so the UI can show them |
| POST | `/api/extraction/submissions` | body `{provider, raw_text}`; returns `{submission_id, attributes_valid, rejected[], warnings[]}` |
| GET | `/api/extraction/submissions` | own submissions (no raw text) |
| DELETE | `/api/extraction/submissions/{id}` | owner only |

## Parsing (`app/extraction/parser.py`)
`extract_json(text) -> dict | ParseError`: try whole text; else fenced blocks; else first balanced `{...}` span found by a brace scanner that respects strings. Take the first candidate that parses as an object with `attributes`.

## Prompt (`app/extraction/prompts/`)
One base template plus a per-provider preamble (e.g. memory/"what you know about me" phrasing). The template embeds the schema (abridged), states: use only what you actually know about me from our conversations, say nothing if unsure, include evidence, no sensitive categories, output JSON only. Prompt version stored with submissions.

## Data (`0003_source_submissions.sql`)
`source_submissions(id, user_id, provider, raw_text, document jsonb, prompt_version, created_at, unique(user_id, provider))`. RLS owner-only.

## Testing
- Unit: parser on fenced / prose / nested braces / strings containing braces / trailing commas (rejected, not repaired).
- Property: `extract_json(any_text)` returns a value or `ParseError`, never raises; for any valid document embedded in random prose, extraction recovers an equal document.
- Integration: submit, replace, delete, 100 KB limit, cross-user access returns 404.
