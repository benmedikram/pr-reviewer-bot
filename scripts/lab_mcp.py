"""Lab: list the tools of the GitHub MCP server with and without --read-only.
Usage: GITHUB_PERSONAL_ACCESS_TOKEN=... python scripts/lab_mcp.py [--schema pull_request_review_write]"""
import asyncio, json, os, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

IMAGE = "ghcr.io/github/github-mcp-server"

async def list_tools(extra):
    params = StdioServerParameters(
        command="docker",
        args=["run", "-i", "--rm", "-e", "GITHUB_PERSONAL_ACCESS_TOKEN", IMAGE, "stdio", *extra],
        env={**os.environ},
    )
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            return (await s.list_tools()).tools

async def main():
    flags = ["--toolsets=pull_requests,repos"]
    full = await list_tools(flags)
    ro = await list_tools(flags + ["--read-only"])
    names_full, names_ro = {t.name for t in full}, {t.name for t in ro}
    print(f"sans --read-only: {len(names_full)} outils / avec: {len(names_ro)} outils")
    print("RETIRES par --read-only:", sorted(names_full - names_ro))
    print("RESTANTS:", sorted(names_ro))
    if "--schema" in sys.argv:
        wanted = sys.argv[sys.argv.index("--schema") + 1]
        for t in full:
            if t.name == wanted:
                schema = getattr(t, "input_schema", None) or getattr(t, "inputSchema", None)
                print(json.dumps(schema, indent=2, default=str))
    only = await list_tools(["--toolsets=pull_requests",
        "--tools=add_comment_to_pending_review,pull_request_review_write"])
    print("session ecriture (tools=...):", sorted(t.name for t in only))
    for ts in ["context", "users", "issues"]:
        t = await list_tools([f"--toolsets={ts}",
            "--tools=add_comment_to_pending_review,pull_request_review_write"])
        print(f"toolsets={ts}:", sorted(x.name for x in t))

asyncio.run(main())
