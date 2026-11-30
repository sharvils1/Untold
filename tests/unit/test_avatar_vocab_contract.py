"""The web app's avatar choices must equal the API's closed lists (spec 07)."""

import re
from pathlib import Path

from app.cards import engine
from app.imagegen import prompt

REPO = Path(__file__).resolve().parents[2]
VOCAB = (REPO / "apps/web/src/lib/studio/avatar-vocab.ts").read_text(encoding="utf-8")
RENDERER_VOCAB = (REPO / "packages/card-renderer/vocabulary.json").read_text(encoding="utf-8")


def ts_list(name: str) -> list[str]:
    body = re.search(rf"export const {name} = \[(.*?)\] as const", VOCAB, re.S)
    assert body, name
    return re.findall(r'"([^"]+)"', body.group(1))


def test_archetypes_moods_and_modes_match_the_api():
    assert ts_list("ARCHETYPES") == list(prompt.ARCHETYPES)
    assert ts_list("MOODS") == list(prompt.MOODS)
    assert ts_list("MODES") == list(prompt.MODES)


def test_palettes_and_motifs_come_from_the_card_vocabulary():
    assert "export { MOTIFS, PALETTES }" in VOCAB
    for name in (*engine.PALETTES, *engine.MOTIFS):
        assert f'"{name}"' in RENDERER_VOCAB


def test_every_avatar_choice_builds_a_prompt():
    for archetype in prompt.ARCHETYPES:
        for palette in engine.PALETTES:
            for motif in engine.MOTIFS:
                spec = {"mode": "abstract", "archetype": archetype, "palette": palette,
                        "motif": motif, "mood": "calm"}  # fmt: skip
                assert prompt.build_prompt(spec)
