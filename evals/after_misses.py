"""Count how many of the sampled missed issues (evals/error_misses.csv) a config finds.

Usage: python evals/after_misses.py agents_v2 --runs 2
Sanity check: python evals/after_misses.py agents --runs 3   (must print 0 of 30,
because the misses were chosen as issues that `agents` never found in 3 runs).
"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

EVALS = Path(__file__).resolve().parent


def load_misses():
    prs = {p["id"]: p for p in json.loads((EVALS / "prs.json").read_text(encoding="utf-8"))}
    rows = []
    with open(EVALS / "error_misses.csv", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            texts = [c["comment"].strip() for c in prs[r["pr"]]["comments"]]
            idx = texts.index(r["known_issue"].strip())  # raises if the text is not found
            rows.append((r["pr"], idx, r["cause"]))
    return rows


def found_in_run(cfg, run, pr, idx):
    path = EVALS / "out" / cfg / f"judged_run{run}.json"
    judged = json.loads(path.read_text(encoding="utf-8"))
    return any(str(idx) in matches for matches in judged.get(pr, []))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()

    misses = load_misses()
    per_run = [0] * args.runs
    found_any, causes_total, causes_found = 0, Counter(), Counter()
    for pr, idx, cause in misses:
        hits = [found_in_run(args.config, r + 1, pr, idx) for r in range(args.runs)]
        for r, h in enumerate(hits):
            per_run[r] += h
        causes_total[cause] += 1
        if any(hits):
            found_any += 1
            causes_found[cause] += 1

    print(f"{args.config}: {found_any} of {len(misses)} missed issues found in at least one of {args.runs} runs")
    print("per run:", ", ".join(f"run{r + 1}: {n}" for r, n in enumerate(per_run)))
    for cause in sorted(causes_total):
        print(f"  {cause:12s} {causes_found[cause]} of {causes_total[cause]}")


if __name__ == "__main__":
    main()