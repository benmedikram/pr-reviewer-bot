# evals/score_runs.py
"""Score one or more configs: judge every posted finding, then compute
precision / recall / F1 / cost, mean and spread over runs, and the noise rule.

    python evals/score.py bare --runs 3
    python evals/score.py bare agents skills full --runs 3
"""
import argparse
import inspect
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from evals import judge as J  # noqa: E402
from evals.gemini_client import DailyLimitReached  # noqa: E402
from evals.metrics import Counts  # noqa: E402

OUT = ROOT / "evals" / "out"
PRICE_IN, PRICE_OUT = 0.15, 0.60  # USD per million tokens (production reference)


def ratio(a, b):
    return a / b if b else 0.0


def known_texts(prs_path):
    texts = {}
    for p in json.loads(Path(prs_path).read_text("utf-8")):
        texts[p["id"]] = [
            c if isinstance(c, str) else (c.get("comment") or c.get("text") or c.get("body"))
            for c in p["comments"]
        ]
    return texts


def counts_for(results, judged):
    """Micro-aggregate one run. judged[pr_id] = list (one per finding) of sets of known ids."""
    posted = correct = known = found = 0
    for r in results:
        sets = [set(s) for s in judged.get(r["id"], [])]
        known += r["known"]
        posted += len(r.get("posted") or [])
        correct += sum(1 for s in sets if s)
        found += len(set().union(*sets)) if sets else 0
    return Counts(posted, correct, known, found)


def metrics_of(c, results):
    p, r = ratio(c.correct, c.posted), ratio(c.found, c.known)
    f1 = ratio(2 * p * r, p + r)
    tin = sum(x.get("tokens_in", 0) for x in results)
    tout = sum(x.get("tokens_out", 0) for x in results)
    cost = (tin * PRICE_IN + tout * PRICE_OUT) / 1e6
    return {"precision": p, "recall": r, "f1": f1,
            "cost_per_pr": cost / max(len(results), 1), "posted": c.posted}


def mean_spread(values):
    return sum(values) / len(values), max(values) - min(values)


def is_noise(a, b):
    """a, b = (mean, spread). A difference within the larger spread is noise."""
    return abs(a[0] - b[0]) <= max(a[1], b[1])


def load_runs(name, n, expect):
    runs = []
    for i in range(1, n + 1):
        path = OUT / name / f"run{i}.json"
        if not path.exists():
            raise SystemExit(f"{name}: {path.name} is missing")
        runs.append(json.loads(path.read_text("utf-8")))
    for i, run in enumerate(runs, 1):
        errors = [r["id"] for r in run if r.get("error")]
        if errors:
            raise SystemExit(f"{name} run{i}: errors on {errors}; rerun run.py")
        if len(run) != expect:
            raise SystemExit(f"{name} run{i}: {len(run)} PRs, expected {expect}; "
                             f"the run is incomplete, finish it first")
    return runs


def make_client(spec, daily_limit, pause):
    params = inspect.signature(J.make_client).parameters
    kw = {k: v for k, v in (("daily_limit", daily_limit), ("pause", pause)) if k in params}
    return J.make_client(spec, **kw)


def judge_run(client, results, texts, path):
    judged = json.loads(path.read_text("utf-8")) if path.exists() else {}
    for r in results:
        pid = r["id"]
        if pid in judged:
            continue
        sets = J.judge_pr(client, texts[pid], r.get("posted") or [], run=1)
        if sets is None:
            raise SystemExit(f"judge returned an unusable reply for {pid}")
        judged[pid] = [sorted(map(str, s)) for s in sets]
        path.write_text(json.dumps(judged, indent=1), "utf-8")
    return judged


def score_config(name, args, client, texts):
    runs = load_runs(name, args.runs, args.expect)
    per_run = []
    for i, results in enumerate(runs, 1):
        for r in results:
            if r["known"] != len(texts[r["id"]]):
                raise SystemExit(f"{r['id']}: known={r['known']} but prs.json has "
                                 f"{len(texts[r['id']])} comments")
        judged = judge_run(client, results, texts, OUT / name / f"judged_run{i}.json")
        per_run.append(metrics_of(counts_for(results, judged), results))
    summary = {k: mean_spread([m[k] for m in per_run])
               for k in ("precision", "recall", "f1", "cost_per_pr", "posted")}
    skipped = sum(1 for r in runs[0] if r.get("skipped"))
    (OUT / name / "score.json").write_text(
        json.dumps({"runs": per_run, "summary": summary, "skipped_prs": skipped}, indent=1), "utf-8")
    return summary


def show(name, s):
    def f(k, fmt):
        m, sp = s[k]
        return f"{fmt % m} (±{fmt % sp})"
    return (f"{name:8} P {f('precision', '%.3f')} | R {f('recall', '%.3f')} | "
            f"F1 {f('f1', '%.3f')} | cost/PR ${f('cost_per_pr', '%.5f')}")


class LazyClient:
    """Build the judge client only when a judgement is missing (a clean checkout needs no API key)."""

    def __init__(self, factory):
        self.factory, self._client = factory, None

    def complete(self, prompt, run=1):
        if self._client is None:
            self._client = self.factory()
        return self._client.complete(prompt, run)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("configs", nargs="+")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--expect", type=int, default=30, help="PRs expected per run")
    ap.add_argument("--judge-model", default=J.DEFAULT_JUDGE)
    ap.add_argument("--daily-limit", type=int, default=450)
    ap.add_argument("--pause", type=float, default=4.5)
    ap.add_argument("--prs", default=str(ROOT / "evals" / "prs.json"))
    args = ap.parse_args()

    texts = known_texts(args.prs)
    client = LazyClient(lambda: make_client(args.judge_model, args.daily_limit, args.pause))
    summaries = {}
    try:
        for name in args.configs:
            summaries[name] = score_config(name, args, client, texts)
            print(show(name, summaries[name]))
    except DailyLimitReached as e:
        print(f"STOPPED: judge daily limit reached ({e}). Rerun after the reset; "
              f"finished PRs are cached.")
        sys.exit(2)

    base = args.configs[0]
    for name in args.configs[1:]:
        for k in ("precision", "recall", "f1"):
            d = summaries[name][k][0] - summaries[base][k][0]
            verdict = "noise" if is_noise(summaries[name][k], summaries[base][k]) else "real"
            print(f"  {name} vs {base}  {k}: {d:+.3f} -> {verdict}")


if __name__ == "__main__":
    main()