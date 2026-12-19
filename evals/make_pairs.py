"""Builds the 30 blind pairs (finding, known issue) that you label by hand to validate the judge.
   python evals/make_pairs.py  -> evals/judge_pairs.csv (to fill in) + evals/judge_pairs_key.json
Pairs come from the bare config, run 1. The sheet shows no score and no model opinion."""
import csv
import json
import math
import random
import re
from collections import Counter
from pathlib import Path

EVALS = Path(__file__).parent
SEED, N_PAIRS, MAX_PER_PR = 2026, 30, 3
WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]{3,}")


def words(text):
    return {w.lower() for w in WORD.findall(text)}


def score(a, b):
    wa, wb = words(a), words(b)
    return len(wa & wb) / math.sqrt(len(wa) * len(wb)) if wa and wb else 0.0


prs = {p["id"]: p for p in json.loads((EVALS / "prs.json").read_text(encoding="utf-8"))}
heldout = set(json.loads((EVALS / "split.json").read_text(encoding="utf-8"))["heldout"])
run = json.loads((EVALS / "out" / "bare" / "run1.json").read_text(encoding="utf-8"))

cands = []
for r in run:
    if r["id"] in heldout:
        raise SystemExit("A held-out PR appears in the run: stop.")
    known = prs[r["id"]]["comments"]
    for f in r.get("posted", []):
        best = max(range(len(known)), key=lambda i: score(f["message"], known[i]["comment"]))
        cands.append({"pr": r["id"], "file": f["file"], "line": f["line"], "message": f["message"],
                      "known_index": best, "known": known[best]["comment"],
                      "score": score(f["message"], known[best]["comment"])})

cands.sort(key=lambda c: c["score"], reverse=True)
rng = random.Random(SEED)
third = len(cands) // 3
groups = [cands[:third], cands[third:2 * third], cands[2 * third:]]
chosen, per_pr = [], Counter()
for g in groups:
    g = g[:]
    rng.shuffle(g)
    taken = 0
    for c in g:
        if taken == N_PAIRS // 3:
            break
        if per_pr[c["pr"]] >= MAX_PER_PR:
            continue
        per_pr[c["pr"]] += 1
        chosen.append(c)
        taken += 1
rng.shuffle(chosen)

rows, key = [], []
for n, c in enumerate(chosen, 1):
    pid = f"P{n:02d}"
    rows.append([pid, c["pr"], f"{c['file']}:{c['line']}", c["message"], c["known"], "", ""])
    key.append({"pair_id": pid, "pr": c["pr"], "file": c["file"], "line": c["line"],
                "known_index": c["known_index"]})

with open(EVALS / "judge_pairs.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh, delimiter=";")
    w.writerow(["pair_id", "pr", "finding_location", "finding", "known_issue", "human_same", "notes"])
    w.writerows(rows)
(EVALS / "judge_pairs_key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
print(f"{len(rows)} pairs from {len(cands)} candidate findings, {len(per_pr)} PRs")