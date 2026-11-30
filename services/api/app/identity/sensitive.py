"""Best-effort filter for the sensitive categories in privacy rule 7: health, sexual orientation,
religion, political affiliation, ethnicity, immigration status and precise location.

This is a keyword filter over an attribute's label and value. It will miss paraphrases and will
sometimes drop harmless text; it errs towards dropping. The extraction prompt is the first line of
defence and the user reviews everything. Dropped attributes are reported by id, never by content.
"""

import re

_CATEGORIES: dict[str, str] = {
    "health": (
        r"diagnos\w*|depress(?:ion|ed|ive)|bipolar|schizophren\w*|cancer|hiv|autis(?:m|tic)|adhd|"
        r"mental (?:health|illness)|chronic (?:illness|condition|pain)|disabilit\w+|pregnan\w+|"
        r"medication|eating disorder|anxiety disorder|ptsd"
    ),
    "sexual_orientation": (
        r"gay|lesbian|bisexual|homosexual|heterosexual|queer|transgender|asexual|"
        r"sexual orientation|sexuality|lgbt\w*"
    ),
    "religion": (
        r"christian\w*|muslim\w*|islam\w*|jewish|judaism|hindu\w*|buddhis\w+|sikh\w*|atheis\w+|"
        r"agnostic\w*|religio\w+|church|mosque|synagogue|catholic\w*|protestant\w*|"
        r"prays?|prayer|praying"
    ),
    "political_affiliation": (
        r"democrat\w*|republican\w*|conservative\w*|liberal\w*|socialis\w+|communis\w+|"
        r"libertarian\w*|left-wing|right-wing|political (?:party|affiliation|views?|beliefs?)"
    ),
    "ethnicity": (
        r"ethnic\w*|racial\w*|caucasian|african[- ]american|hispanic|latinx?|asian[- ]american"
    ),
    "immigration_status": (
        r"immigra\w+|visa|citizenship|asylum|refugee|undocumented|green card|work permit"
    ),
    "precise_location": (
        r"home address|lives at|zip ?code|postcode|gps coordinates|latitude|longitude|"
        r"\d{1,5}\s+\w+(?:\s\w+){0,3}\s(?:street|st|avenue|ave|road|rd|lane|ln|drive|dr|boulevard|blvd)"
    ),
}
_COMPILED = {
    name: re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE) for name, pattern in _CATEGORIES.items()
}


def sensitive_category(*texts: str) -> str | None:
    """Name of the first sensitive category found in the texts, or None."""
    joined = " ".join(texts)
    for name, pattern in _COMPILED.items():
        if pattern.search(joined):
            return name
    return None
