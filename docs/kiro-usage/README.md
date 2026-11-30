# Kiro usage: configuration and evidence

Status key: **Verified** = executed and observed. **Configured** = file exists, not yet observed working inside Kiro. **Not done**.

| Capability | Status | Evidence / note |
|---|---|---|
| Steering (6 files in `.kiro/steering`) | Configured | Written. Loading in the Kiro IDE steering panel not yet checked. |
| Specs (12, each with requirements, design, tasks) | Verified (structure) | `tests/unit/test_spec_helpers.py` asserts 12 specs × 3 documents with tasks. Content review pending. |
| Project MCP server `tools/untold-mcp` | Verified (server), Configured (IDE) | `smoke_test.py` started it over stdio with a real MCP client and called `next_task` (returned task 1.1), `check_public_routes`, `list_specs`. Workspace `.kiro/settings/mcp.json` is **not created**: writes to that path are denied by a permission rule in this session. The server is referenced by the `backend-engineer` and `privacy-reviewer` agents (`mcpServers`); the IDE-level entry must be added by the user (snippet in `tools/untold-mcp/README.md`). |
| Hypothesis property tests | Verified | `tests/property/test_spec_tasks_parser.py`: 2 properties, 200 examples each. Run: 6 tests passed (unit + property). Domain property tests start with specs 02 to 04. |
| Hooks (3 in `.kiro/hooks`) | Configured | Files written in the Kiro hook format. Not yet triggered in the IDE. |
| Custom agents (4 in `.kiro/agents`) | Configured | Written in the Kiro CLI agent format. Not yet launched. |
| Kiro Powers | Not done | None installed. Candidate: a Supabase power, to evaluate when spec 01 reaches the database tasks. |
| Frontend foundation (task 1.6) | Verified (build, 50 unit/component tests, Edge browser QA at 5 widths) | `task-1.6-evidence.md`; screenshots in `screenshots/task-1.6-qa/`. Not checked: Safari/Firefox, screen readers, real devices. |
| OpenAI image model access | Not done | Blocked on API key. See `openai-model-verification.md`. |

## Reproduce the verified items
```
cd tools/untold-mcp
uv run --python 3.12 pytest ../../tests -q     # 6 passed
uv run --python 3.12 python smoke_test.py       # lists tools, prints next task
```
Note: `mcp` is pinned `<2` because mcp 2.x renamed `FastMCP`; found when the first smoke run failed.

## Next step for evidence
Open the repo in Kiro IDE, confirm steering, MCP server connection, and hooks appear, then update this table.
