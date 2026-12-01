"""Print a SYNTHETIC reply for an UNTOLD extraction prompt, so the paste-back journey can be tried
without connecting any AI account. The content is fictional and every evidence line says so.
This is not AI output and must never be presented as such.

    uv run python tools/demo/sample_reply.py prompt.txt          # prompt copied from the app
    uv run python tools/demo/sample_reply.py prompt.txt --variant 2   # a second, partly different "provider"

Paste the printed JSON into the import box of the same provider the prompt was made for.
"""

import json
import re
import sys
from datetime import UTC, datetime

COMMON = [
    ("interest", "Lighthouses", "Is drawn to lighthouses and the people who kept them.", 0.8),
    ("interest", "Night walks", "Walks after dark to think and to notice small sounds.", 0.7),
    ("goal", "Write a first novel", "Wants to finish a novel set on a remote coast.", 0.6),
]
EXTRA = {
    1: [
        (
            "personality_trait",
            "Quiet curiosity",
            "Asks careful questions and waits for the answer.",
            0.6,
        )
    ],
    2: [("creative_expression", "Hand-drawn maps", "Draws maps of imaginary places.", 0.6)],
}


def main() -> int:
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    text = open(args[0], encoding="utf-8").read()
    variant = int(args[args.index("--variant") + 1]) if "--variant" in args else 1
    eid = re.search(r'source\.extraction_id`: "([0-9a-fA-F-]{36})"', text)
    prov = re.search(r'source\.provider`: "([a-z0-9_-]+)"', text)
    if not eid or not prov:
        sys.exit("this does not look like an UNTOLD extraction prompt")
    provider = prov.group(1)
    rows = COMMON + EXTRA.get(variant, EXTRA[1])
    doc = {
        "schema_version": "1.0",
        "source": {
            "provider": provider,
            "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "extraction_id": eid.group(1),
            "chunk": {"index": 1, "total": 1},
        },
        "attributes": [
            {
                "id": re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-"),
                "category": category,
                "label": label,
                "value": value,
                "evidence": [
                    {
                        "provider": provider,
                        "kind": "observation",
                        "text": "Synthetic demo evidence. Not from a real AI conversation.",
                    }
                ],
                "confidence": confidence,
                "status": "proposed",
                "visibility": "private",
            }
            for category, label, value, confidence in rows
        ],
    }
    print(json.dumps(doc, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
