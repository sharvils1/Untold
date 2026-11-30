# 02 Identity schema and validation (P0)

## Goal
One canonical, versioned schema for identity data that extraction, reconciliation, review, cards and profiles all share.

## Requirements
1. The system SHALL define `identity.schema.json` (JSON Schema 2020-12) in `packages/identity-schema` with a `schema_version`.
2. An **Identity Document** SHALL contain `schema_version`, `source` (`provider`, `generated_at`, `extraction_id`, optional `chunk {index, total}` for output split across messages), optional `unknowns[]` (strings, max 20, each max 200 chars: topics the assistant could not determine, kept instead of guessed), and `attributes[]`. `provider` is one of `chatgpt`, `claude`, `gemini`, `generic_json`. Evidence `kind` separates explicit facts (`quote`, `observation`) from `inference`.
3. Each **Attribute** SHALL have: `id`, `category`, `label`, `value`, `evidence[]`, `confidence` (0..1), `status` (`proposed|confirmed|edited|rejected`), `visibility` (`private|connections|public`).
4. `category` SHALL be one of: `interest`, `value`, `strength`, `communication_style`, `creative_expression`, `goal`, `personality_trait`, `archetype`, `custom`.
5. Each **Evidence** item SHALL have `provider`, `kind` (`quote|observation|inference`) and `text` (max 500 chars).
6. WHEN a document is validated THEN the system SHALL return either a valid typed document or a list of errors with JSON paths.
7. New attributes from extraction SHALL default to `status: proposed` and `visibility: private`; input claiming another default SHALL be overridden.
8. Attributes in forbidden sensitive categories (see `privacy.md` rule 7) SHALL be removed with a recorded `dropped` warning.
9. Limits: max 60 attributes, label ≤ 80 chars, value ≤ 400 chars, max 5 evidence items per attribute.
10. Unknown fields SHALL be rejected (`additionalProperties: false`).

## Acceptance criteria
- Valid fixtures pass in Python and TypeScript; invalid fixtures fail with correct paths.
- Pydantic models and TS types both pass the contract test against the JSON Schema.
- Property tests described in `testing.md` pass.
