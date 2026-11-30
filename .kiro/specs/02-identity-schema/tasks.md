# 02 Tasks

- [ ] 2.1 Write `identity.schema.json` v1.0 and 6 valid + 8 invalid fixtures in `tests/fixtures/identity/`. Tests: `jsonschema` validates fixtures as expected.
- [ ] 2.2 Pydantic models + `normalize_label` + slug id. Tests: unit boundaries.
- [ ] 2.3 `validate_document` returning typed errors with JSON paths. Tests: unit + property (valid round-trip, mutation fails).
- [ ] 2.4 Sensitive-category filter and default override (proposed/private). Tests: property (no forbidden category survives; defaults always applied).
- [ ] 2.5 Generate TS types; add contract test Pydantic ⇄ schema. Tests: contract test in `tests/unit`.
