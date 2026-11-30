import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "untold-mcp"))
import specs  # noqa: E402


def test_all_twelve_specs_have_three_documents():
    status = specs.spec_status(ROOT)
    assert len(status) == 12
    for s in status:
        assert s["files"] == ["design.md", "requirements.md", "tasks.md"], s["spec"]
        assert s["tasks_total"] > 0, s["spec"]


def test_next_task_is_first_unchecked():
    expected = None
    for d in specs.spec_dirs(ROOT):
        pending = [
            x
            for x in specs.parse_tasks((d / "tasks.md").read_text(encoding="utf-8"))
            if not x["done"]
        ]
        if pending:
            expected = (d.name, pending[0]["id"])
            break
    t = specs.next_task(ROOT)
    assert (t["spec"], t["id"]) == expected


def test_public_route_check_flags_repository_import(tmp_path):
    f = tmp_path / "services" / "api" / "app" / "profiles" / "public_routes.py"
    f.parent.mkdir(parents=True)
    f.write_text("from app.identity.repository import load\n")
    assert len(specs.check_public_routes(tmp_path)) == 1


def test_public_route_check_clean(tmp_path):
    f = tmp_path / "services" / "api" / "app" / "profiles" / "public_routes.py"
    f.parent.mkdir(parents=True)
    f.write_text("from app.privacy.serializer import public_view\n")
    assert specs.check_public_routes(tmp_path) == []
