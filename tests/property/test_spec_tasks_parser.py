import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "untold-mcp"))
import specs  # noqa: E402

TITLE = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs", "Zl", "Zp")), min_size=1, max_size=40
).filter(lambda s: s.strip() == s and s != "")


@settings(max_examples=200, deadline=None)
@given(st.text())
def test_parse_never_raises(text):
    assert isinstance(specs.parse_tasks(text), list)


@settings(max_examples=200, deadline=None)
@given(st.lists(st.tuples(st.booleans(), TITLE), max_size=20))
def test_roundtrip_done_flags(items):
    lines = [f"- [{'x' if d else ' '}] {i}.1 {t}" for i, (d, t) in enumerate(items)]
    parsed = specs.parse_tasks("\n".join(lines))
    assert [t["done"] for t in parsed] == [d for d, _ in items]
