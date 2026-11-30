# 03 Multi-provider extraction (P0)

## Goal
The user copies a structured prompt into any AI assistant they use, then pastes the answer back. Several providers (ChatGPT, Claude, Gemini, Other) are supported per user.

## Requirements
1. WHEN the user chooses a provider THEN the system SHALL show a copyable extraction prompt that asks for a single JSON document matching the identity schema, and forbids sensitive categories.
2. WHEN the user pastes provider output and submits THEN the API SHALL extract the JSON (tolerating Markdown code fences and surrounding prose), validate it per spec 02, and store it as a `source_submission` owned by the user.
3. IF the output contains no parseable JSON THEN the system SHALL return `{code:"no_json_found"}` and the UI SHALL tell the user what to retry, without storing anything.
4. IF validation fails THEN the system SHALL return errors with paths. The UI SHALL show them in plain language.
5. IF validation partly succeeds (some attributes invalid) THEN the system SHALL keep valid attributes, list the rejected ones, and ask the user to confirm continuing.
6. The user SHALL be able to submit from 1 to 5 providers, one submission per provider at a time; resubmitting replaces that provider's previous submission after confirmation.
7. The system SHALL store the raw pasted text privately (owner-only) and SHALL NOT include it in any public view or OpenAI request.
8. Paste size SHALL be limited to 100 KB.
9. The system SHALL NOT call any non-OpenAI AI provider and SHALL NOT invent an extraction result when none is supplied.

## Acceptance criteria
- Fixtures from at least two real providers (captured manually, committed with personal data removed) parse correctly.
- Fenced, unfenced, and prose-wrapped JSON all parse.
- Oversized and non-JSON input produce typed errors, never a 500.
- Property: arbitrary text input never raises an unhandled exception.
