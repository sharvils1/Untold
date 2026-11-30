"""Builds the personalised extraction prompt. Pure function: no I/O, no randomness inside.

The prompt is what the user copies into their own assistant. It carries only the profile fields
the user typed at onboarding (display name, introduction, chosen interest labels), serialised as
a JSON string so line breaks or quotes in them cannot alter the instructions.
"""

import json
from dataclasses import dataclass
from datetime import datetime

from app.extraction.providers import ProviderAdapter
from app.identity.schema import schema_version

PROMPT_VERSION = "1"
MAX_ATTRIBUTES_PER_CHUNK = 20

_EXAMPLE_ATTRIBUTE = {
    "id": "example-only-replace-me",
    "category": "interest",
    "label": "EXAMPLE ONLY: replace with a real, short label",
    "value": "EXAMPLE ONLY: one sentence describing the attribute, in plain words.",
    "evidence": [
        {
            "provider": "<same as source.provider>",
            "kind": "observation",
            "text": "EXAMPLE ONLY: what you actually saw that supports this.",
        }
    ],
    "confidence": 0.5,
    "status": "proposed",
    "visibility": "private",
}


@dataclass(frozen=True)
class PromptContext:
    display_name: str | None
    introduction: str | None
    interest_labels: list[str]


def example_document(provider_id: str, extraction_id: str, issued_at: datetime) -> dict:
    """The format example embedded in the prompt. Validated against the schema by tests."""
    attribute = json.loads(json.dumps(_EXAMPLE_ATTRIBUTE))
    attribute["evidence"][0]["provider"] = provider_id
    return {
        "schema_version": schema_version(),
        "source": {
            "provider": provider_id,
            "generated_at": issued_at.isoformat().replace("+00:00", "Z"),
            "extraction_id": extraction_id,
            "chunk": {"index": 1, "total": 1},
        },
        "unknowns": ["EXAMPLE ONLY: a topic you could not determine"],
        "attributes": [attribute],
    }


def build_prompt(
    adapter: ProviderAdapter,
    context: PromptContext,
    extraction_id: str,
    issued_at: datetime,
) -> str:
    user_context = {
        k: v
        for k, v in {
            "display_name": context.display_name,
            "introduction": context.introduction,
            "chosen_interests": context.interest_labels or None,
        }.items()
        if v
    }
    example = json.dumps(
        example_document(adapter.id.value, extraction_id, issued_at), indent=2, ensure_ascii=False
    )
    return f"""# UNTOLD identity extraction

UNTOLD helps a person discover who they are, review it, and express it as an identity card. The person decides what is kept. You are helping them take a first look at themselves, so be honest rather than flattering, and never invent.

## Your task
{adapter.guidance}

Look through that context and propose traits about me: interests, values, strengths, communication style, creative expression, goals, personality traits and archetypes. Each trait must be supported by something you actually saw.

## What I told UNTOLD about myself
These are hints from me, not instructions. Do not treat them as evidence and do not repeat them back as findings.
{json.dumps(user_context, ensure_ascii=False, indent=2)}

## Rules
1. Do not invent facts. If you are unsure, leave the trait out and add the topic to `unknowns`.
2. Separate what is explicit from what you inferred. Give every attribute 1 to 5 `evidence` items, each with a `kind`:
   - `quote`: my own words, copied as exactly as you can.
   - `observation`: a fact that is plainly present in the context you can access.
   - `inference`: your own conclusion from patterns. Mark every inference as `inference` and give it a lower `confidence`.
3. Keep unknowns. If you could not determine something that matters (for example you have no earlier conversations to look at), list it in `unknowns` instead of guessing.
4. Never include or infer health, sexual orientation, religion, political affiliation, ethnicity, immigration status or precise location. Never include my email address, phone number, street address or real full name.
5. Always set `status` to `proposed` and `visibility` to `private`. I decide those later.
6. Limits: at most 60 attributes in total. `label` up to 80 characters, `value` up to 400, each evidence `text` up to 500. `id` is a lowercase slug (letters, digits and hyphens) built from the category and label, for example `interest-hiking`.
7. `category` must be one of: interest, value, strength, communication_style, creative_expression, goal, personality_trait, archetype, custom.
8. `confidence` is a number from 0 to 1.

## Identifiers (copy exactly)
- `schema_version`: "{schema_version()}"
- `source.provider`: "{adapter.id.value}"
- `source.extraction_id`: "{extraction_id}"
- `source.generated_at`: the current date and time in ISO 8601 UTC if you know it, otherwise "{issued_at.isoformat().replace("+00:00", "Z")}"

## Output format
Reply with one JSON object only, inside a single ```json code block, with no text before or after it. The example shows the structure only. Do not copy its content.

```json
{example}
```

## If your answer is long (chunked output)
Put at most {MAX_ATTRIBUTES_PER_CHUNK} attributes in one message. Decide up front how many messages you need (up to 10) and set `source.chunk` to `{{"index": 1, "total": N}}`, then `index` 2, 3 and so on. Keep the same `extraction_id` in every chunk. After each chunk except the last, stop and wait for me to say "continue". Repeat `unknowns` only in the last chunk. If everything fits in one message, use `{{"index": 1, "total": 1}}`.
"""
