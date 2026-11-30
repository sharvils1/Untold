# untold-mcp

Read-only project MCP server (stdio). Tools: `list_specs`, `next_task`, `read_spec`, `check_public_routes`.

## Register in Kiro
Add to `.kiro/settings/mcp.json` (workspace root):
```json
{
  "mcpServers": {
    "untold": {
      "command": "uv",
      "args": ["run", "--python", "3.12", "--project", "tools/untold-mcp", "python", "tools/untold-mcp/server.py"],
      "autoApprove": ["list_specs", "next_task", "read_spec", "check_public_routes"]
    }
  }
}
```

## Verify
`uv run --python 3.12 python smoke_test.py`
