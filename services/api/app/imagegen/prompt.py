"""Avatar art direction (spec 07 section C). Pure.

The prompt is built from closed vocabularies only. There is no free-text field and no identity
text, so nothing private can reach the image model through it.
"""

import hashlib
from collections.abc import Mapping
from typing import Any

from app.cards import engine

MODES = ("archetype", "abstract", "photo")
ARCHETYPES = (
    "wanderer", "keeper", "alchemist", "cartographer", "storyteller", "guardian",
    "trickster", "seer", "maker", "sage", "dreamer", "lantern-bearer",
)  # fmt: skip
MOODS = ("calm", "fierce", "wistful", "playful", "solemn", "luminous")
CONSENT_VERSION = "photo-consent-1"
CONSENT_TEXT = (
    "I agree that this photo is sent to OpenAI once, to be redrawn as an illustrated avatar. "
    "UNTOLD removes its metadata (including location) first, does not keep the photo, and sends "
    "nothing else about me with it. The photo shows only me, or someone who agreed."
)
PROMPT_VERSION = "avatar-1"

_PALETTE_WORDS = {
    "ember": "warm ember orange, charcoal and soft gold",
    "moonlit": "pale moonlight blue, silver and deep navy",
    "verdigris": "weathered copper green, teal and bone white",
    "violet": "deep violet, plum and faint lilac",
    "bone": "bone white, parchment and dark umber",
    "tide": "sea blue, slate and foam white",
    "rust": "rust red, ochre and dark brown",
    "ink": "ink black, midnight indigo and a single pale highlight",
}
_MOTIF_WORDS = {
    "moon": "a crescent moon",
    "keyhole": "a keyhole",
    "candle": "a candle flame",
    "mirror": "an ornate hand mirror",
    "thread": "a loose red thread",
    "lantern": "a hanging lantern",
    "door": "a slightly open door",
    "compass": "a worn compass",
}
_MOOD_WORDS = {
    "calm": "calm", "fierce": "fierce", "wistful": "wistful", "playful": "playful",
    "solemn": "solemn", "luminous": "luminous and hopeful",
}  # fmt: skip
_STYLE = (
    "Hand-painted gothic storybook illustration, dark moody background, soft candle-like light. "
    "The image contains no text, letters, numbers, signs, logos or watermark."
)
KEYS = ("mode", "archetype", "palette", "motif", "mood")


class SpecError(ValueError):
    pass


def validate_spec(spec: Mapping[str, Any]) -> dict[str, str]:
    """The spec as a clean dict, or SpecError. Unknown keys and values are errors."""
    if set(spec) != set(KEYS):
        raise SpecError("Unexpected avatar choices.")
    checks = {
        "mode": MODES, "archetype": ARCHETYPES, "palette": engine.PALETTES,
        "motif": engine.MOTIFS, "mood": MOODS,
    }  # fmt: skip
    for key, allowed in checks.items():
        if spec[key] not in allowed:
            raise SpecError(f"Unknown {key}.")
    return {k: str(spec[k]) for k in KEYS}


def build_prompt(spec: Mapping[str, Any]) -> str:
    s = validate_spec(spec)
    colours = _PALETTE_WORDS[s["palette"]]
    motif = _MOTIF_WORDS[s["motif"]]
    mood = _MOOD_WORDS[s["mood"]]
    if s["mode"] == "archetype":
        return (
            f"A stylised illustrated avatar of an imaginary character in the spirit of "
            f"the {s['archetype']} archetype: a centred bust portrait, {mood} mood, palette of "
            f"{colours}, with {motif} subtly in the background. It is not a real or named "
            f"person. {_STYLE}"
        )
    if s["mode"] == "abstract":
        return (
            f"An abstract symbolic emblem inspired by the {s['archetype']} archetype, with no "
            f"human figure: layered shapes and light, {mood} mood, palette of {colours}, "
            f"with {motif} as the central symbol. {_STYLE}"
        )
    return (
        f"Redraw the person in the supplied photo as a stylised illustrated avatar in the "
        f"spirit of the {s['archetype']} archetype, keeping their pose and general features. "
        f"{mood} mood, palette of {colours}, with {motif} subtly in the background. {_STYLE}"
    )


def prompt_hash(spec: Mapping[str, Any]) -> str:
    """Binds a confirmation to exactly what will be sent (prompt and whether a photo goes too)."""
    s = validate_spec(spec)
    material = f"{PROMPT_VERSION}\n{s['mode'] == 'photo'}\n{build_prompt(s)}"
    return hashlib.sha256(material.encode()).hexdigest()
