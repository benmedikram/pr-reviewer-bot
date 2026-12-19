# Estimates calls, tokens and days needed for the ablation. No model call, no network.
# Usage: python evals/plan_quota.py [--set ablation|dev] [--max-prs N] [--runs 3] [--budget 200000]
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from reviewer import llm
from reviewer.chunking import chunk_diff
from reviewer.diff import annotate_diff

EVALS = Path(__file__).parent
MAX_CHARS, PAUSE_S, CHARS_PER_TOKEN, TOOL_FACTOR = 6000, 30, 3.5, 1.5

ap = argparse.ArgumentParser()
ap.add_argument("--set", default="ablation", choices=["ablation", "dev"])
ap.add_argument("--max-prs", type=int, default=0)
ap.add_argument("--runs", type=int, default=3)
ap.add_argument("--budget", type=int, default=200_000, help="tokens per day")
args = ap.parse_args()

ids = json.loads((EVALS / "split.json").read_text(encoding="utf-8"))[args.set]
if args.max_prs:
    ids = ids[: args.max_prs]

# Real usage of week 1, to compare with the estimate.
calls = tin = tout = 0
for f in (EVALS / "runs").glob("*.json"):
    u = json.loads(f.read_text(encoding="utf-8")).get("usage", {})
    calls, tin, tout = calls + u.get("calls", 0), tin + u.get("input_tokens", 0), tout + u.get("output_tokens", 0)
avg_out = tout / calls if calls else 600
if calls:
    print(f"Week 1 actual: {calls} calls, {tin / calls:.0f} input and {avg_out:.0f} output tokens per call on average")

n_calls = chunk_chars = 0
for i in ids:
    diff = (EVALS / "diffs" / f"{i}.diff").read_text(encoding="utf-8")
    chunks = chunk_diff(diff, MAX_CHARS)
    n_calls += len(chunks)
    chunk_chars += sum(len(annotate_diff(c)) for c in chunks)

playbook = EVALS / "playbooks" / "click_AGENTS.md"
playbook_chars = len(playbook.read_text(encoding="utf-8")) if playbook.exists() else 3000
skills_chars = sum(len(p.read_text(encoding="utf-8")) for p in (EVALS.parent / "skills").glob("*/SKILL.md"))
base = {"bare": len(llm.GENERIC_TEMPLATE),
        "agents": len(llm.PLAYBOOK_TEMPLATE) + playbook_chars}
base["skills"] = base["agents"] + skills_chars
base["full"] = base["skills"] + 800  # tool instructions
factor = {"bare": 1, "agents": 1, "skills": 1, "full": TOOL_FACTOR}

print(f"\n{len(ids)} PRs ({args.set}), {n_calls} model calls per config per run, {args.runs} runs")
print(f"{'config':<8}{'calls/run':>10}{'tokens/run':>12}{'all runs':>12}{'days':>7}{'pause h':>9}")
grand = 0
for name in ("bare", "agents", "skills", "full"):
    c = n_calls * factor[name]
    tokens = (chunk_chars + n_calls * base[name]) / CHARS_PER_TOKEN * factor[name] + c * avg_out
    allruns = tokens * args.runs
    grand += allruns
    hours = c * args.runs * PAUSE_S / 3600
    print(f"{name:<8}{c:>10.0f}{tokens:>12,.0f}{allruns:>12,.0f}{allruns / args.budget:>7.1f}{hours:>9.1f}")
print(f"\nTOTAL {grand:,.0f} tokens = {grand / args.budget:.1f} days at {args.budget:,} tokens/day (+ the judge calls)")
print(f"Assumptions: {CHARS_PER_TOKEN} chars/token, full config x{TOOL_FACTOR} calls, {PAUSE_S}s pause between calls.")