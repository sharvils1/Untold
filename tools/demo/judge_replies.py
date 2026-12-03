"""The two SYNTHETIC source submissions for the judge account (one "ChatGPT", one "Claude").

They are fictional, written for the demo. They are NOT output from a real assistant and must never
be described as such. Every evidence line starts with "Synthetic demo evidence".

The overlaps are deliberate, so reconciliation has something real to find (the engine itself is
deterministic and unchanged; it decides what each pair is):

- agreement:     "Walks after dark", "Night owl", "Write a field guide", plain explanations
- variation:     "Hand-drawn maps" (same subject, different content)
- contradiction: "Planner" (ChatGPT) against "Improviser" (Claude)
- unique:        one or two observations only one source made
- a low-confidence inference ("Perfectionist") that the guest rejects during review
"""

from datetime import UTC, datetime

SYNTH = "Synthetic demo evidence"

# (id, category, label, value, evidence kind, confidence)
CHATGPT = [
    (
        "interest-walks-after-dark",
        "interest",
        "Walks after dark",
        "Takes walks after dark to think problems through.",
        "quote",
        0.8,
    ),
    (
        "interest-hand-drawn-maps",
        "interest",
        "Hand-drawn maps",
        "Draws maps of places that only exist in stories.",
        "observation",
        0.7,
    ),
    (
        "personality-trait-planner",
        "personality_trait",
        "Planner",
        "Plans projects carefully before starting them.",
        "observation",
        0.7,
    ),
    (
        "personality-trait-night-owl",
        "personality_trait",
        "Night owl",
        "Does their best thinking late at night.",
        "observation",
        0.8,
    ),
    (
        "goal-field-guide",
        "goal",
        "Write a field guide",
        "Wants to write a field guide to ordinary rituals.",
        "quote",
        0.6,
    ),
    (
        "creative-expression-found-objects",
        "creative_expression",
        "Cabinet of found objects",
        "Keeps a cabinet of small objects found on walks.",
        "observation",
        0.6,
    ),
    (
        "strength-plain-explanations",
        "strength",
        "Plain explanations",
        "Explains technical ideas in plain words.",
        "quote",
        0.7,
    ),
    (
        "personality-trait-perfectionist",
        "personality_trait",
        "Perfectionist",
        "Probably a perfectionist about details.",
        "inference",
        0.35,
    ),
]

CLAUDE = [
    (
        "interest-walks-after-dark",
        "interest",
        "Walks after dark",
        "Takes long walks after dark to think things through.",
        "observation",
        0.75,
    ),
    (
        "interest-hand-drawn-maps",
        "interest",
        "Hand-drawn maps",
        "Sketches floor plans of buildings from memory.",
        "observation",
        0.6,
    ),
    (
        "personality-trait-improviser",
        "personality_trait",
        "Improviser",
        "Works best when plans stay loose and open to change.",
        "observation",
        0.65,
    ),
    (
        "personality-trait-night-owl",
        "personality_trait",
        "Night owl",
        "Does their best thinking late in the evening.",
        "observation",
        0.7,
    ),
    (
        "goal-field-guide",
        "goal",
        "Write a field guide",
        "Wants to write a field guide to everyday rituals.",
        "observation",
        0.7,
    ),
    (
        "strength-plain-explanations",
        "strength",
        "Plain explanations",
        "Explains technical ideas in plain language.",
        "observation",
        0.7,
    ),
    (
        "communication-style-asks-first",
        "communication_style",
        "Asks before asserting",
        "Asks a question before offering an opinion.",
        "observation",
        0.7,
    ),
    (
        "value-slow-craft",
        "value",
        "Slow, careful craft",
        "Would rather make one thing well than many things quickly.",
        "observation",
        0.7,
    ),
]

ROWS = {"chatgpt": CHATGPT, "claude": CLAUDE}
PROVIDER_NAME = {"chatgpt": "ChatGPT", "claude": "Claude"}


def reply(provider: str, extraction_id: str) -> dict:
    """The pasted document for one provider, in the exact shape the import endpoint expects."""
    name = PROVIDER_NAME[provider]
    return {
        "schema_version": "1.0",
        "source": {
            "provider": provider,
            "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "extraction_id": extraction_id,
            "chunk": {"index": 1, "total": 1},
        },
        "attributes": [
            {
                "id": attr_id,
                "category": category,
                "label": label,
                "value": value,
                "evidence": [
                    {
                        "provider": provider,
                        "kind": kind,
                        "text": f"{SYNTH} ({name} sample). Not from a real AI conversation.",
                    }
                ],
                "confidence": confidence,
                "status": "proposed",
                "visibility": "private",
            }
            for attr_id, category, label, value, kind, confidence in ROWS[provider]
        ],
    }


# What the guest decides while reviewing each source, by label.
REVIEW = {
    "chatgpt": {
        "reject": ["Perfectionist"],
        "edit": {
            "Cabinet of found objects": (
                "Cabinet of found objects",
                "Keeps a cabinet of small things found on walks, each with a note.",
            )
        },
    },
    "claude": {
        "reject": [],
        "edit": {
            "Asks before asserting": (
                "Asks before asserting",
                "Asks a question first, because the answer is often different from the guess.",
            )
        },
    },
}

# Decisions about reconciled groups, found by a label inside the group.
EDITED_CONTRADICTION = (
    "Plans the work, improvises the play",
    "Plans serious projects carefully and keeps the creative side loose.",
)
# Statements that become public after promotion (everything else stays private).
PUBLIC_LABELS = {
    "Walks after dark",
    "Night owl",
    "Write a field guide",
    "Plain explanations",
    "Plans the work, improvises the play",
    "Hand-drawn maps",
}

DEFERRED_LABEL = "Slow, careful craft"  # left undecided on purpose: a visible open question
PROMOTABLE = ("accept", "edit", "keep_multiple")


def decision_for(kind: str, labels: set[str]) -> tuple[str, str | None, str | None]:
    """The guest's decision about one reconciled group: (action, edited label, edited value).

    One rule, used by the seed (to record the decision through the API) and by the public
    walkthrough export (to show it), so the two can never disagree.
    """
    if DEFERRED_LABEL in labels:
        return "defer", None, None
    if kind == "variation":
        return "keep_multiple", None, None
    if kind == "contradiction":
        return "edit", *EDITED_CONTRADICTION
    return "accept", None, None
