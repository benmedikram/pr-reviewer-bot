# Probes a model on the Gemini OpenAI-compatible endpoint.
#   python evals/probe_model.py --list
#   python evals/probe_model.py --model <id from --list>
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent))
load_dotenv()
KEY = os.getenv("GEMINI_API_KEY")
BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
EVALS = Path(__file__).parent


def call(path, payload=None):
    req = urllib.request.Request(
        BASE + path, data=json.dumps(payload).encode() if payload else None,
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:600]


ap = argparse.ArgumentParser()
ap.add_argument("--list", action="store_true")
ap.add_argument("--model")
ap.add_argument("--pr", default="grafana-79265")
args = ap.parse_args()
if not KEY:
    sys.exit("GEMINI_API_KEY missing from .env")

if args.list:
    status, data = call("/models")
    if status != 200:
        sys.exit(f"HTTP {status}: {data}")
    for m in data["data"]:
        if any(s in m["id"].lower() for s in ("gemma", "flash-lite")):
            print(m["id"])
    sys.exit()

from reviewer import llm  # noqa: E402  (templates and finding cleaner)
from reviewer.chunking import chunk_diff  # noqa: E402
from reviewer.diff import annotate_diff  # noqa: E402
from reviewer.llm_tools import READ_FILE_TOOL  # noqa: E402

split = json.loads((EVALS / "split.json").read_text(encoding="utf-8"))
if args.pr in split["heldout"]:
    sys.exit("This PR is in the sealed held-out set. Pick another one with --pr.")
pr = next(p for p in json.loads((EVALS / "prs.json").read_text(encoding="utf-8")) if p["id"] == args.pr)
diff = (EVALS / "diffs" / f"{args.pr}.diff").read_text(encoding="utf-8")
diff = chunk_diff(diff, 6000)[0]  # first chunk only, like one runner call
prompt = llm.GENERIC_TEMPLATE.format(diff=annotate_diff(diff))

print(f"== Test 1: JSON mode on {args.pr} (first chunk, {len(diff)} chars)")
t0 = time.time()
status, data = call("/chat/completions", {
    "model": args.model, "temperature": 0,
    "messages": [{"role": "user", "content": prompt}],
    "response_format": {"type": "json_object"}})
print("status", status, f"{time.time() - t0:.1f}s")
if status == 200:
    text = data["choices"][0]["message"]["content"]
    print("usage:", data.get("usage"))
    try:
        parsed = json.loads(text)
        found = parsed if isinstance(parsed, list) else parsed.get("findings", [])
        cleaned = llm._clean(found)
        print("valid JSON, findings after cleaning:", len(cleaned))
        for f in cleaned[:8]:
            print(f"  {f['file']}:{f['line']} {f['severity']} {f['confidence']} {f['message'][:110]}")
    except Exception as e:
        print("NOT valid JSON:", type(e).__name__, "| start of reply:", text[:200])
else:
    print(data)

print("\nReference issues of this PR:")
for c in pr["comments"]:
    print("  -", c["comment"][:130])

print("\n== Test 2: tool calling")
status, data = call("/chat/completions", {
    "model": args.model, "temperature": 0,
    "messages": [{"role": "user", "content": "Use the read_file tool to read the file README.md."}],
    "tools": [READ_FILE_TOOL]})
print("status", status)
if status == 200:
    msg = data["choices"][0]["message"]
    calls = msg.get("tool_calls") or []
    print("finish_reason:", data["choices"][0].get("finish_reason"),
          "| tool calls:", [c["function"]["name"] for c in calls])
else:
    print(data)