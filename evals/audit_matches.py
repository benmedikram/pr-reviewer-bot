# evals/audit_matches.py   usage: python evals/audit_matches.py bare 1 12
import json, random, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
name, run, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
prs = {p["id"]: p for p in json.loads((ROOT / "evals/prs.json").read_text("utf-8"))}
results = json.loads((ROOT / f"evals/out/{name}/run{run}.json").read_text("utf-8"))
judged = json.loads((ROOT / f"evals/out/{name}/judged_run{run}.json").read_text("utf-8"))

def idx(k):  # "A" -> 0, "0" -> 0
    return ord(k) - 65 if k.isalpha() else int(k)

pairs = []
for r in results:
    for f, ks in zip(r.get("posted") or [], judged.get(r["id"], [])):
        for k in ks:
            c = prs[r["id"]]["comments"][idx(k)]
            c = c if isinstance(c, str) else (c.get("comment") or c.get("text") or c.get("body"))
            pairs.append((r["id"], f, c))
random.Random(7).shuffle(pairs)
for i, (pid, f, c) in enumerate(pairs[:n], 1):
    print(f"--- {i}  {pid}\nFINDING: {f['message']}\nKNOWN:   {c}\n")
print(f"({len(pairs)} matched pairs in total)")