"""Sonde la lecture MCP. Usage: python scripts\\probe_read.py pat|app owner/repo PR"""
import asyncio, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
from reviewer.mcp_session import read_session

load_dotenv()


def get_token(mode: str, repo: str) -> str:
    if mode == "pat":
        return os.environ["GITHUB_PERSONAL_ACCESS_TOKEN"]
    from reviewer.github_auth import get_installation_id_for_repo, get_installation_token
    return get_installation_token(get_installation_id_for_repo(repo))


async def main(mode: str, repo: str, pr: int):
    owner, name = repo.split("/", 1)
    token = get_token(mode, repo)
    async with read_session(token) as s:
        print(f"[{mode}] outils exposes: {len(s.tool_names)}")
        for method in ("get", "get_diff"):
            out = await s.call("pull_request_read",
                {"owner": owner, "repo": name, "pullNumber": pr, "method": method})
            print(f"--- {method}: {len(out)} caracteres")
            print(repr(out[:250]))


mode, repo, pr = sys.argv[1], sys.argv[2], int(sys.argv[3])
try:
    asyncio.run(main(mode, repo, pr))
except Exception as e:
    print(f"[{mode}] ECHEC: {type(e).__name__}: {str(e)[:300]}")