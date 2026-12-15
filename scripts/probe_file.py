"""Usage: python scripts\\probe_file.py owner/repo PR path   (shows how get_file_contents answers)"""
import asyncio, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv()
from reviewer.github_auth import get_installation_id_for_repo, get_installation_token
from reviewer.mcp_session import read_session


async def main(repo, pr, path):
    owner, name = repo.split("/", 1)
    token = get_installation_token(get_installation_id_for_repo(repo))
    async with read_session(token) as s:
        out = await s.call("get_file_contents",
                           {"owner": owner, "repo": name, "path": path, "ref": f"refs/pull/{pr}/head"},
                           resources_only=True)
    print("caracteres:", len(out), "| lignes:", len(out.splitlines()))
    print("debut:", repr(out[:300]))


asyncio.run(main(sys.argv[1], int(sys.argv[2]), sys.argv[3]))
