"""Usage: python scripts\\probe_langfuse.py owner/repo PR
Affiche seulement des compteurs, jamais la cle."""
import asyncio, json, os, re, sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import requests
from dotenv import load_dotenv
load_dotenv()
from reviewer.adapters import McpReader
from reviewer.github_auth import get_installation_id_for_repo, get_installation_token
from reviewer.mcp_session import read_session


async def planted_keys(repo, pr):
    token = get_installation_token(get_installation_id_for_repo(repo))
    async with read_session(token) as s:
        diff = await McpReader(s).get_diff(repo, pr)
    return set(re.findall(r"AKIA[A-Z2-7]{16}", diff))


def fetch_observations(since, until):
    host = os.environ["LANGFUSE_HOST"].rstrip("/")
    auth = (os.environ["LANGFUSE_PUBLIC_KEY"], os.environ["LANGFUSE_SECRET_KEY"])
    items, cursor = [], None
    while True:
        params = {"limit": 1000, "fields": "core,basic,io,metadata",
                  "fromStartTime": since, "toStartTime": until}
        if cursor:
            params["cursor"] = cursor
        r = requests.get(f"{host}/api/public/v2/observations", auth=auth,
                         params=params, timeout=120)
        if r.status_code != 200:
            print(f"   HTTP {r.status_code}: {r.text[:200]}")
            break
        body = r.json()
        items += body.get("data", [])
        cursor = (body.get("meta") or {}).get("cursor")
        if not cursor:
            break
    return items


keys = asyncio.run(planted_keys(sys.argv[1], int(sys.argv[2])))
now = datetime.now(timezone.utc)
fmt = "%Y-%m-%dT%H:%M:%SZ"
items = fetch_observations((now - timedelta(days=2)).strftime(fmt), (now + timedelta(hours=1)).strftime(fmt))
blobs = [json.dumps(i, default=str) for i in items]
print("cles plantees trouvees dans le diff:", len(keys))
print("observations analysees:", len(items))
print("controle positif 'UNTRUSTED DATA':", sum("UNTRUSTED DATA" in b for b in blobs))
print("controle positif 'guard:secret_found':", sum("guard:secret_found" in b for b in blobs))
print("observations contenant la cle plantee:", sum(any(k in b for k in keys) for b in blobs))