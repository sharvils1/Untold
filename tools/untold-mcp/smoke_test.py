"""Start the server over stdio with a real MCP client and call its tools. Run: uv run python smoke_test.py"""
import asyncio

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> None:
    params = StdioServerParameters(command="uv", args=["run", "--python", "3.12", "--project", ".", "python", "server.py"])
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            print("tools:", sorted(t.name for t in (await s.list_tools()).tools))
            print("next_task:", (await s.call_tool("next_task", {})).content[0].text)
            print("check_public_routes:", [c.text for c in (await s.call_tool("check_public_routes", {})).content])
            print("list_specs items:", len((await s.call_tool("list_specs", {})).content))


asyncio.run(main())
