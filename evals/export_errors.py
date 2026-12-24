"""Export the samples to tag for the error analysis (ablation PRs only, never held-out)."""
import csv
import json
import random
from pathlib import Path

E = Path(__file__).resolve().parent
prs = {p["id"]: p for p in json.loads((E / "prs.json").read_text("utf-8"))}
ablation = set(json.loads((E / "split.json").read_text("utf-8"))["ablation"])


def idx(k):
    return ord(k) - 65 if k.isalpha() else int(k)


def load(cfg, n):
    res = json.loads((E / "out" / cfg / f"run{n}.json").read_text("utf-8"))
    jud = json.loads((E / "out" / cfg / f"judged_run{n}.json").read_text("utf-8"))
    return res, jud


wrong, found, posted = {}, {}, {}
for cfg in ("agents", "skills", "bare"):
    for n in (1, 2, 3):
        res, jud = load(cfg, n)
        for r in res:
            for f, ks in zip(r.get("posted") or [], jud.get(r["id"], [])):
                if cfg == "agents":
                    posted[r["id"]] = posted.get(r["id"], 0) + 1
                    found.setdefault(r["id"], set()).update(idx(k) for k in ks)
                if not ks:
                    wrong.setdefault((r["id"], f["file"], f["line"]), (cfg, f["message"]))

rng = random.Random(7)
keys = sorted(wrong)
rng.shuffle(keys)
with (E / "error_wrong.csv").open("w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh, delimiter=";")
    w.writerow(["n", "pr", "config", "location", "finding", "cause"])
    for i, k in enumerate(keys[:50], 1):
        w.writerow([i, k[0], wrong[k][0], f"{k[1]}:{k[2]}", wrong[k][1], ""])

miss = [(pid, i) for pid in sorted(ablation) for i in range(len(prs[pid]["comments"]))
        if i not in found.get(pid, set())]
rng.shuffle(miss)
with (E / "error_misses.csv").open("w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh, delimiter=";")
    w.writerow(["n", "pr", "known_issue", "agents_findings_on_pr_3runs", "diff", "cause"])
    for i, (pid, j) in enumerate(miss[:30], 1):
        c = prs[pid]["comments"][j]
        c = c if isinstance(c, str) else (c.get("comment") or c.get("text") or c.get("body"))
        w.writerow([i, pid, c, posted.get(pid, 0), f"evals/diffs/{pid}.diff", ""])
print(f"wrong findings available: {len(keys)} (exported {min(50, len(keys))}); "
      f"missed known issues available: {len(miss)} (exported {min(30, len(miss))})")