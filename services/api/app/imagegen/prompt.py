"""Avatar art direction (spec 07 section C). Pure.

The prompt is built from closed vocabularies only. There is no free-text field and no identity
text, so nothing private can reach the image model through it.
"""

import hashlib
import re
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
PROMPT_VERSION = "avatar-2"
# How the character looks. These describe the generated figure only, never the user's gender
# identity or verified age, and are never inferred from anything: the user picks them.
GENDER_PRESENTATIONS = ("masculine", "feminine", "androgynous", "no_preference", "custom")
APPARENT_AGES = ("teen", "20s", "30s", "40s", "50plus", "no_preference")
NOTE_MAX = 80
_NOTE_RE = re.compile(r"^[A-Za-z][A-Za-z ,'-]*$")
# Words that would steer the image model away from appearance, or into sensitive categories.
_NOTE_BLOCKED = re.compile(
    r"\b(?:ignore|instructions?|prompts?|system|text|caption|logos?|watermark|https?|www|nude|"
    r"naked|sexual|child|children|kid|kids|baby|toddler|infant|minor|religion|religious|muslim|"
    r"christian|jewish|hindu|sikh|buddhist|gay|lesbian|trans|transgender|disabled|disability|"
    r"ethnic|ethnicity|race|racial|political)\b"
)
_GENDER_WORDS = {
    "masculine": (
        "a clearly masculine-presenting character with masculine facial structure, such as a "
        "defined jaw and brow, and masculine styling"
    ),
    "feminine": (
        "a clearly feminine-presenting character with feminine facial structure, such as softer "
        "jaw and cheek contours, and feminine styling"
    ),
    "androgynous": (
        "an androgynous character whose face and styling blend masculine and feminine features "
        "without leaning clearly either way"
    ),
}
_AGE_WORDS = {
    "teen": "a teenager, about 15 to 19 years old, with youthful but not childlike features",
    "20s": "a young adult in their twenties, about 20 to 29 years old",
    "30s": "an adult in their thirties, about 30 to 39 years old, with a mature, unlined look",
    "40s": "an adult in their forties, about 40 to 49 years old, with subtle signs of maturity",
    "50plus": (
        "an adult aged 50 or older, with dignified maturity, some grey in the hair and gentle "
        "lines, not frail"
    ),
}

_PALETTE_WORDS = {
    "ember": "warm ember orange, charcoal and soft gold",
    "moonlit": "pale moonlight blue, silver and deep navy",
    "verdigris": "weathered copper green, teal and bone white",
    "violet": "deep violet, plum and faint lilac",
    "bone": "bone white, parchment and dark umber",
    "tide": "sea blue, slate and foam white",
    "rust": "rust red, ochre and dark brown",
    "ink": "deep midnight indigo, ink blue and a single pale gold highlight",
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
    "Premium cinematic character portrait, polished digital illustration, expressive and "
    "recognizable face, natural skin tones, realistic facial proportions, detailed hair, clean "
    "lighting, controlled shadows, rich tonal contrast, refined composition, subtle magical "
    "atmosphere. Haunted Mirror theme: the background and trim use midnight navy, muted "
    "purple and antique gold with restrained warm lighting; the chosen palette leads for "
    "clothing and key colours. The face is well lit and clearly readable. "
    "Avoid: excessive darkness over the face, muddy or desaturated skin, heavy painterly noise "
    "or grain, generic fantasy character looks, excessively aged or childlike features, "
    "unintended gender cues that differ from the description, "
    "distorted eyes, hands or facial proportions. "
    "The image contains no text, letters, numbers, signs, logos or watermark."
)
_STYLE_ABSTRACT = (
    "Polished digital illustration, clean lighting, rich tonal contrast, refined composition, "
    "subtle magical atmosphere in midnight navy, muted purple and antique gold with restrained "
    "warm lighting; no heavy grain or muddy tones. "
    "The image contains no text, letters, numbers, signs, logos or watermark."
)
KEYS = ("mode", "archetype", "palette", "motif", "mood")
OPTIONAL_KEYS = ("gender_presentation", "apparent_age", "appearance_note")
ALL_KEYS = (*KEYS, *OPTIONAL_KEYS)


class SpecError(ValueError):
    pass


def _clean_note(raw: Any) -> str:
    note = " ".join(str(raw).split())
    if not 1 <= len(note) <= NOTE_MAX:
        raise SpecError(f"Describe the look in 1 to {NOTE_MAX} characters.")
    if not _NOTE_RE.match(note):
        raise SpecError("Use only letters, spaces, commas, hyphens and apostrophes.")
    if _NOTE_BLOCKED.search(note.lower()):
        raise SpecError("Describe only how the character looks, such as hair, build or styling.")
    return note


def validate_spec(spec: Mapping[str, Any]) -> dict[str, str]:
    """The spec as a clean dict, or SpecError. Unknown keys and values are errors.

    The appearance fields are optional so earlier requests stay valid; they default to
    "no preference". The result always carries every key.
    """
    keys = set(spec)
    if not set(KEYS) <= keys or not keys <= set(ALL_KEYS):
        raise SpecError("Unexpected avatar choices.")
    checks = {
        "mode": MODES, "archetype": ARCHETYPES, "palette": engine.PALETTES,
        "motif": engine.MOTIFS, "mood": MOODS,
    }  # fmt: skip
    for key, allowed in checks.items():
        if spec[key] not in allowed:
            raise SpecError(f"Unknown {key}.")
    raw_note = spec.get("appearance_note")
    if spec["mode"] == "abstract":  # no human figure, so appearance choices do not apply
        gender = age = "no_preference"
        raw_note = None
    else:
        gender = spec.get("gender_presentation") or "no_preference"
        age = spec.get("apparent_age") or "no_preference"
    if gender not in GENDER_PRESENTATIONS:
        raise SpecError("Unknown gender_presentation.")
    if age not in APPARENT_AGES:
        raise SpecError("Unknown apparent_age.")
    note = ""
    if gender == "custom":
        note = _clean_note(raw_note or "")
    elif raw_note:
        raise SpecError("A custom description needs the Custom choice.")
    out = {k: str(spec[k]) for k in KEYS}
    out.update(gender_presentation=gender, apparent_age=age, appearance_note=note)
    return out


def _figure(s: Mapping[str, str]) -> str:
    """What the character looks like, from the user's two choices (empty for no preference)."""
    parts = []
    if s["gender_presentation"] == "custom":
        parts.append(f"a character presenting as: {s['appearance_note']}")
    elif s["gender_presentation"] in _GENDER_WORDS:
        parts.append(_GENDER_WORDS[s["gender_presentation"]])
    if s["apparent_age"] in _AGE_WORDS:
        parts.append(f"appearing as {_AGE_WORDS[s['apparent_age']]}")
    if not parts:
        return ""
    return "The figure is " + ", ".join(parts) + ". Keep this appearance consistent. "


def build_prompt(spec: Mapping[str, Any]) -> str:
    s = validate_spec(spec)
    colours = _PALETTE_WORDS[s["palette"]]
    motif = _MOTIF_WORDS[s["motif"]]
    mood = _MOOD_WORDS[s["mood"]]
    figure = _figure(s)
    if s["mode"] == "archetype":
        return (
            f"A stylised illustrated avatar of an imaginary character in the spirit of "
            f"the {s['archetype']} archetype: a centred bust portrait, {mood} mood, palette of "
            f"{colours}, with {motif} subtly in the background. {figure}It is not a real or "
            f"named person. {_STYLE}"
        )
    if s["mode"] == "abstract":
        return (
            f"An abstract symbolic emblem inspired by the {s['archetype']} archetype, with no "
            f"human figure: layered shapes and light, {mood} mood, palette of {colours}, "
            f"with {motif} as the central symbol. {_STYLE_ABSTRACT}"
        )
    return (
        f"Redraw the person in the supplied photo as a stylised illustrated avatar in the "
        f"spirit of the {s['archetype']} archetype, keeping their pose and likeness. "
        f"{figure.replace('The figure is', 'Where it differs from the photo, the figure is')}"
        f"{mood} mood, palette of {colours}, with {motif} subtly in the background. "
        f"{_STYLE}"
    )


def prompt_hash(spec: Mapping[str, Any]) -> str:
    """Binds a confirmation to exactly what will be sent (prompt and whether a photo goes too)."""
    s = validate_spec(spec)
    choices = "|".join(s[k] for k in ALL_KEYS)
    material = f"{PROMPT_VERSION}\n{s['mode'] == 'photo'}\n{choices}\n{build_prompt(s)}"
    return hashlib.sha256(material.encode()).hexdigest()
