"""Pure helpers: read Kiro specs, parse task checkboxes, scan public routes."""
from __future__ import annotations

import re
from pathlib import Path

TASK_RE = re.compile(r"^\s*- \[( |x|X)\] (\S+) (.*)$")
# Route files under these folders serve non-owner audiences.
FORBIDDEN_IN_PUBLIC = re.compile(r"\b(from|import)\b.*\b(repository|repositories)\b")


def parse_tasks(text: str) -> list[dict]:
    """Return [{id, title, done}] for each checkbox line. Never raises."""
    tasks = []
    for line in text.splitlines():
        m = TASK_RE.match(line)
        if m:
            tasks.append({"id": m.group(2), "title": m.group(3).strip(), "done": m.group(1) in "xX"})
    return tasks


def spec_dirs(root: Path) -> list[Path]:
    base = root / ".kiro" / "specs"
    return sorted(p for p in base.iterdir() if p.is_dir()) if base.exists() else []


def spec_status(root: Path) -> list[dict]:
    out = []
    for d in spec_dirs(root):
        f = d / "tasks.md"
        tasks = parse_tasks(f.read_text(encoding="utf-8")) if f.exists() else []
        out.append({
            "spec": d.name,
            "files": sorted(p.name for p in d.glob("*.md")),
            "tasks_total": len(tasks),
            "tasks_done": sum(t["done"] for t in tasks),
        })
    return out


def next_task(root: Path) -> dict | None:
    """First unchecked task in spec order (spec folders are numbered by priority order)."""
    for d in spec_dirs(root):
        f = d / "tasks.md"
        if not f.exists():
            continue
        for t in parse_tasks(f.read_text(encoding="utf-8")):
            if not t["done"]:
                return {"spec": d.name, **t}
    return None


def check_public_routes(root: Path) -> list[dict]:
    """Flag public-route modules that import repositories directly (must use privacy.public_view)."""
    findings = []
    api = root / "services" / "api" / "app"
    if not api.exists():
        return findings
    for f in api.rglob("*.py"):
        if "public" not in f.stem and "public" not in f.parent.name:
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if FORBIDDEN_IN_PUBLIC.search(line):
                findings.append({"file": str(f.relative_to(root)), "line": i, "text": line.strip()})
    return findings
