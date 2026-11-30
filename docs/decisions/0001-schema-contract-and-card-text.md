# ADR 0001: JSON Schema contract; deterministic card text

Status: proposed (within locked decisions; no locked decision changed)

## Decisions
1. `packages/identity-schema/identity.schema.json` is the single source of truth. The Python API and TypeScript app cannot share one type system, so a contract test checks both against the JSON Schema.
2. Card text and layout are rendered deterministically by `card-renderer`. The OpenAI image model produces artwork only. Image models render text unreliably, and identity text must be exact.
3. Reconciliation uses deterministic rules, not an LLM. It is reproducible and property-testable, and it sends no extra personal data to a third party.

## Consequences
Cards "dynamically generated" means generated from live identity data at render time. Artwork is optional and has an honest fallback.
