# evals/check_run.py
# Usage: python evals/check_run.py <label> [<reference label>]
# e.g.   python evals/check_run.py exp2_sentry_run1 exp1_generic_run1
import json
import sys
from pathlib import Path

E = Path(__file__).parent
need = {e["pr"] for e in json.loads((E / "sentry_prs.json").read_text(encoding="utf-8"))}


def load(label):
    res = json.loads((E / "results" / f"{label}.json").read_text(encoding="utf-8"))
    mp = E / "runs" / f"{label}.json"
    return {r["pr"]: r for r in res}, (json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {})


label = sys.argv[1]
res, meta = load(label)
ok = {p for p, r in res.items() if "error" not in r}
print(f"{label}: done {sorted(ok)}")
print(f"missing {sorted(need - ok)}")
for p, r in res.items():
    if "error" in r:
        print(f"  error on {p}: {r['error'][:100]}")
print("COMPLETE" if ok >= need else "NOT COMPLETE")
print(f"findings kept {sum(len(r.get('kept', [])) for r in res.values())}, "
      f"dropped {sum(len(r.get('dropped', [])) for r in res.values())}")
for k in ("condition", "model", "temperature", "prompt_version", "playbook_sha256", "bot_commit",
          "code_uncommitted_changes", "usage", "cost_usd", "date_utc"):
    print(f"  {k}: {meta.get(k)}")

if len(sys.argv) > 2:
    ref, ref_meta = load(sys.argv[2])
    print(f"\nComparison with {sys.argv[2]}")
    for p in sorted(need):
        a, b = res.get(p, {}), ref.get(p, {})
        same = a.get("diff_sha256") == b.get("diff_sha256") and a.get("chunk_sizes") == b.get("chunk_sizes")
        print(f"  PR {p}: same diff and same chunks: {same}")
    for k in ("model", "temperature", "bot_commit", "max_chars"):
        print(f"  {k}: {meta.get(k)} vs {ref_meta.get(k)}")