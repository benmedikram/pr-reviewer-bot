# Fixes the dev / held-out / ablation split once, with a seed. Usage: python evals/make_split.py
# Held-out ids are deliberately NOT printed: nobody looks at them before week 7.
import json
import random
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
SEED, MAX_CHANGED, HELDOUT_PER_REPO, ABLATION_SIZE = 2026, 800, 2, 30

prs = json.loads((HERE / "prs.json").read_text(encoding="utf-8"))
changed = {m["id"]: m["primary"]["changed"]
           for m in json.loads((HERE / "diff_manifest.json").read_text(encoding="utf-8"))}
big = sorted(p["id"] for p in prs if changed[p["id"]] > MAX_CHANGED)
rng = random.Random(SEED)

heldout = []
for repo in sorted({p["repo"] for p in prs}):
    pool = sorted(p["id"] for p in prs if p["repo"] == repo and changed[p["id"]] <= MAX_CHANGED)
    heldout += rng.sample(pool, HELDOUT_PER_REPO)
dev = sorted(p["id"] for p in prs if p["id"] not in heldout)
ablation = sorted(rng.sample(sorted(i for i in dev if i not in big), ABLATION_SIZE))

out = {"seed": SEED, "rule": f"heldout: {HELDOUT_PER_REPO} per repo among PRs <= {MAX_CHANGED} changed lines; "
       f"ablation: {ABLATION_SIZE} dev PRs <= {MAX_CHANGED} changed lines",
       "heldout": sorted(heldout), "dev": dev, "ablation": ablation, "over_limit": big}
(HERE / "split.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

by_id = {p["id"]: p for p in prs}
issues = lambda ids: sum(len(by_id[i]["comments"]) for i in ids)
print(f"dev      {len(dev):3d} PRs, {issues(dev):3d} reference issues")
print(f"held-out {len(heldout):3d} PRs, {issues(heldout):3d} reference issues (ids not shown)")
print(f"ablation {len(ablation):3d} PRs, {issues(ablation):3d} reference issues")
print("ablation by repo:", dict(Counter(by_id[i]["repo"] for i in ablation)))
print("over the 800-line limit (all in dev):", big)