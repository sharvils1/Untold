# UNTOLD

Discover yourself. Express yourself. Find your people.

An identity-first social platform. Launch experience: **The Haunted Mirror** (Kiroween 2026).

## Status
Foundation only: steering, 12 specs, and project tooling. No application code yet. See `docs/kiro-usage/README.md` for what is configured and verified.

## Layout
`.kiro/` steering, specs, hooks, agents, MCP config · `apps/web` · `services/api` · `packages/*` · `database/` · `tests/` · `tools/untold-mcp` · `docs/`

## Working method
Spec-driven. Run the **Next task briefing** hook (or the `next_task` MCP tool), implement one task test-first, tick it in `tasks.md` when its tests pass.

## Run the tooling tests
```
cd tools/untold-mcp
uv run --python 3.12 pytest ../../tests -q
```
Copy `.env.example` to `.env` for local config. Never commit `.env`.
