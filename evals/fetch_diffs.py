# Downloads the diff of every PR/commit in evals/prs.json into evals/diffs/ (git-ignored)
# and writes evals/diff_manifest.json (tracked: status, sizes, sha256). Usage:
#   python evals/fetch_diffs.py
import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
DIFFS = HERE / "diffs"
DIFFS.mkdir(exist_ok=True)
TOKEN = os.environ.get("GITHUB_PERSONAL_ACCESS_TOKEN") or os.environ.get("GITHUB_TOKEN")
MAX_LINES = 800  # same threshold as reviewer/guards.py
MIRROR_RE = re.compile(r"https://github\.com/([^/]+/[^/]+)/pull/(\d+)")


def fetch(api_path):
    req = urllib.request.Request(
        f"https://api.github.com{api_path}",
        headers={"Accept": "application/vnd.github.v3.diff", "User-Agent": "pr-reviewer-evals",
                 **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read().decode("utf-8", errors="replace"), "ok"
    except urllib.error.HTTPError as e:
        return None, f"http {e.code}"
    except Exception as e:  # network error
        return None, f"error {type(e).__name__}"


def stats(text):
    lines = text.splitlines()
    added = sum(1 for l in lines if l.startswith("+") and not l.startswith("+++"))
    removed = sum(1 for l in lines if l.startswith("-") and not l.startswith("---"))
    files = sum(1 for l in lines if l.startswith("diff --git"))
    return {"files": files, "added": added, "removed": removed, "changed": added + removed,
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}


def get(name, api_path):
    out = DIFFS / name
    if out.exists():
        text, status = out.read_text(encoding="utf-8"), "ok (cached)"
    else:
        text, status = fetch(api_path)
        if text is not None:
            out.write_text(text, encoding="utf-8")
    return {"file": name, "status": status, **(stats(text) if text is not None else {})}


print("auth:", "token" if TOKEN else "NONE (60 requests/hour, may not be enough)")
manifest = []
for pr in json.loads((HERE / "prs.json").read_text(encoding="utf-8")):
    if pr["kind"] == "pr":
        api = f"/repos/{pr['repo']}/pulls/{pr['ref']}"
    else:
        api = f"/repos/{pr['repo']}/commits/{pr['ref']}"
    entry = {"id": pr["id"], "kind": pr["kind"], "primary": get(f"{pr['id']}.diff", api)}
    m = MIRROR_RE.fullmatch(pr.get("mirror_url") or "")
    if pr["kind"] == "commit" and m:
        entry["mirror"] = get(f"{pr['id']}.mirror.diff", f"/repos/{m.group(1)}/pulls/{m.group(2)}")
        a, b = entry["primary"].get("sha256"), entry["mirror"].get("sha256")
        entry["mirror_identical"] = bool(a and a == b)
    manifest.append(entry)
    p = entry["primary"]
    print(f"{pr['id']:<18} {p['status']:<12} changed={p.get('changed', '-')!s:>6}"
          + (f"  mirror={entry['mirror']['status']} identical={entry['mirror_identical']}" if "mirror" in entry else ""))

(HERE / "diff_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
ok = [e for e in manifest if e["primary"]["status"].startswith("ok")]
big = [e for e in ok if e["primary"]["changed"] > MAX_LINES]
print(f"\nFetched: {len(ok)}/{len(manifest)}")
print(f"Over {MAX_LINES} changed lines (summary only in the bot): {len(big)}")
print("Failed:", [e["id"] for e in manifest if e not in ok])