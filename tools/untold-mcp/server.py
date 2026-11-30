"""UNTOLD project MCP server (stdio). Read-only. Run: uv run --project tools/untold-mcp python tools/untold-mcp/server.py"""
from pathlib import Path

from mcp.server.fastmcp import FastMCP

import specs

ROOT = Path(__file__).resolve().parents[2]
mcp = FastMCP("untold")


@mcp.tool()
def list_specs() -> list[dict]:
    """List each spec with its files and task completion counts."""
    return specs.spec_status(ROOT)


@mcp.tool()
def next_task() -> dict | None:
    """Return the first unchecked task across specs in numeric order, or null."""
    return specs.next_task(ROOT)


@mcp.tool()
def read_spec(spec: str, document: str = "requirements") -> str:
    """Read one spec document. document: requirements | design | tasks."""
    if document not in {"requirements", "design", "tasks"} or "/" in spec or "\\" in spec or ".." in spec:
        raise ValueError("invalid spec or document name")
    f = ROOT / ".kiro" / "specs" / spec / f"{document}.md"
    if not f.exists():
        raise FileNotFoundError(f"{spec}/{document}.md not found")
    return f.read_text(encoding="utf-8")


@mcp.tool()
def check_public_routes() -> list[dict]:
    """Privacy check: public route modules importing repositories directly instead of privacy.public_view."""
    return specs.check_public_routes(ROOT)


if __name__ == "__main__":
    mcp.run()
