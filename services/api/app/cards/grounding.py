"""Word-level grounding of model-written text (spec 07 requirement 8.4). Pure.

A word in AI-written text passes only if it is a function word or occurs (after light plural and
possessive folding) in the label or value of a claim the text is allowed to use. Negations,
quantities, intensifiers, numbers and every noun, verb, adjective and adverb must come from the
claims. This cannot prove that meaning is kept, which is why a person reviews every proposal.
"""

import re
from collections.abc import Iterable, Mapping
from typing import Any

# Function words: they carry no fact about the person. `not`, `no`, `never`, `always`, `very`,
# `most`, `only`, `every`, `can`, `will`, `also` and numbers are deliberately not here.
FUNCTION_WORDS = frozenset(
    """
    a an the and or but nor so yet of in on at to for from with without by about as into onto over
    under between among through during before after than then this that these those it its
    i me my we our us you your he him his she her they them their
    is am are was were be been being has have had having do does did
    who whom whose which what where when while if there here
    """.split()
)
_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
INFERRED_MARK = re.compile(r"\binferred:\s*", re.IGNORECASE)


def tokens(text: str) -> list[str]:
    out = []
    for raw in _WORD.findall(text.casefold()):
        word = raw.replace("’", "'")
        if word.endswith("'s"):
            word = word[:-2]
        out.append(word.replace("'", ""))
    return out


def variants(word: str) -> set[str]:
    """The word and its plural-folded forms. Digits are exact only."""
    forms = {word}
    if any(ch.isdigit() for ch in word):
        return forms
    if len(word) > 3 and word.endswith("s"):
        forms.add(word[:-1])
    if len(word) > 4 and word.endswith("es"):
        forms.add(word[:-2])
    if len(word) > 4 and word.endswith("ies"):
        forms.add(word[:-3] + "y")
    return forms


def vocabulary(claims: Iterable[Mapping[str, Any]]) -> set[str]:
    allowed: set[str] = set()
    for claim in claims:
        for word in tokens(f"{claim['label']} {claim['value']}"):
            allowed |= variants(word)
    return allowed


def unsupported_words(text: str, allowed: set[str]) -> list[str]:
    """Words of `text` that are neither function words nor in `allowed`."""
    bad = []
    for word in tokens(INFERRED_MARK.sub("", text)):
        if word in FUNCTION_WORDS or variants(word) & allowed:
            continue
        bad.append(word)
    return bad
