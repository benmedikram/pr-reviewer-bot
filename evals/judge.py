"""LLM judge: which known issues does each review finding describe?
   python evals/judge.py validate [--judge-model models/gemini-3.1-flash-lite]
Validation compares the judge with the 30 pairs you labelled by hand (evals/judge_pairs.csv)."""
import argparse
import csv
import io
import json
import math
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from evals.gemini_client import Client  # noqa: E402

EVALS = Path(__file__).parent
DEFAULT_JUDGE = "models/gemini-3.1-flash-lite"
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
THRESHOLD = 0.85

PROMPT = """You are checking an automated code review against a list of known issues.

Known issues (each is a real defect in this pull request):
{known}

Review findings from the bot:
{findings}

For each finding, list which known issues it describes. A finding matches a known issue only if it points to the SAME defect (same root cause), even if it is worded differently or placed on a neighbouring line. A finding about the same code but a different defect does not match. A vague or generic finding does not match. A finding may match no known issue, one, or rarely several.

Respond with a JSON object with one entry for every finding, for example:
{{"matches": [{{"finding": 1, "known": ["A"]}}, {{"finding": 2, "known": []}}]}}
"""


def build_prompt(known_texts, findings):
    known = "\n".join(f"{LETTERS[i]}. {t.strip()[:700]}" for i, t in enumerate(known_texts))
    flist = "\n".join(f"{i}. [{f['file']}:{f['line']}] {f['message'].strip()[:500]}"
                      for i, f in enumerate(findings, 1))
    return PROMPT.format(known=known, findings=flist)


def parse_judgement(text, n_findings, n_known):
    """Returns one set of known-issue indexes per finding, or None if the reply is not usable JSON."""
    try:
        entries = json.loads(text)["matches"]
    except (ValueError, KeyError, TypeError):
        return None
    out = [set() for _ in range(n_findings)]
    for e in entries if isinstance(entries, list) else []:
        try:
            i, letters = int(e["finding"]) - 1, e.get("known", [])
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if not 0 <= i < n_findings or not isinstance(letters, list):
            continue
        for letter in letters:
            idx = LETTERS.find(str(letter).strip().upper()[:1]) if str(letter).strip() else -1
            if 0 <= idx < n_known:
                out[i].add(idx)
    return out


def judge_pr(client, known_texts, findings, run=1):
    """One call per PR; one retry (as a separate cached run) if the reply is not valid JSON."""
    if not findings:
        return []
    prompt = build_prompt(known_texts, findings)
    for attempt in range(2):
        out = client.complete(prompt, run + 100 * attempt)
        parsed = parse_judgement(out["text"], len(findings), len(known_texts))
        if parsed is not None:
            return parsed
    return None


def agreement(pairs):
    return sum(a == b for a, b in pairs) / len(pairs)


def cohen_kappa(pairs):
    n = len(pairs)
    po = agreement(pairs)
    ya, yb = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    pe = ya * yb + (1 - ya) * (1 - yb)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def read_pairs(path):
    raw = Path(path).read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    head = text.splitlines()[0]
    delim = ";" if head.count(";") > head.count(",") else ","
    return list(csv.DictReader(io.StringIO(text), delimiter=delim))


def make_client(spec, daily_limit, pause):
    if spec.startswith("groq:"):
        key = os.getenv("GROQ_API_KEY")
        if not key:
            sys.exit("GROQ_API_KEY is missing from .env")
        return Client(spec[5:], EVALS / "cache", daily_limit=daily_limit, pause=pause,
                      api_key=key, base_url="https://api.groq.com/openai/v1")
    return Client(spec, EVALS / "cache", daily_limit=daily_limit, pause=pause)


def validate(spec, daily_limit, pause):
    rows = read_pairs(EVALS / "judge_pairs.csv")
    key = {k["pair_id"]: k for k in json.loads((EVALS / "judge_pairs_key.json").read_text(encoding="utf-8"))}
    missing = [r["pair_id"] for r in rows if (r["human_same"] or "").strip().lower() not in ("y", "n")]
    if missing:
        sys.exit(f"Label every pair with y or n in human_same first. Missing: {missing}")
    prs = {p["id"]: p for p in json.loads((EVALS / "prs.json").read_text(encoding="utf-8"))}
    run = {r["id"]: r for r in json.loads((EVALS / "out" / "bare" / "run1.json").read_text(encoding="utf-8"))}
    client = make_client(spec, daily_limit, pause)
    norm = lambda s: " ".join(s.split())  # noqa: E731
    judged, results = {}, []
    for r in rows:
        k, human = key[r["pair_id"]], r["human_same"].strip().lower() == "y"
        findings = run[k["pr"]]["posted"]
        if k["pr"] not in judged:
            judged[k["pr"]] = judge_pr(client, [c["comment"] for c in prs[k["pr"]]["comments"]], findings)
        mapping = judged[k["pr"]]
        idx = next((i for i, f in enumerate(findings) if norm(f["message"]) == norm(r["finding"])), None)
        if idx is None:
            idx = next(i for i, f in enumerate(findings) if f["file"] == k["file"] and f["line"] == k["line"])
        verdict = None if mapping is None else k["known_index"] in mapping[idx]
        results.append({"pair_id": r["pair_id"], "human": human, "judge": verdict,
                        "finding": r["finding"][:140], "known": r["known_issue"][:140]})

    usable = [x for x in results if x["judge"] is not None]
    pairs = [(x["human"], x["judge"]) for x in usable]
    acc, kappa = agreement(pairs), cohen_kappa(pairs)
    both_y = sum(a and b for a, b in pairs)
    both_n = sum(not a and not b for a, b in pairs)
    print(f"judge model: {spec}")
    print(f"pairs: {len(results)} ({len(results) - len(usable)} unusable judge replies)")
    print(f"agreement: {acc:.1%}  kappa: {kappa:.2f}  -> {'PASS' if acc >= THRESHOLD else 'BELOW'} the {THRESHOLD:.0%} bar")
    print(f"both yes {both_y} | both no {both_n} | judge yes, human no {sum(b and not a for a, b in pairs)} "
          f"| judge no, human yes {sum(a and not b for a, b in pairs)}")
    for x in usable:
        if x["human"] != x["judge"]:
            print(f"\n{x['pair_id']} human={'y' if x['human'] else 'n'} judge={'y' if x['judge'] else 'n'}\n"
                  f"  finding: {x['finding']}\n  known:   {x['known']}")
    (EVALS / "judge_validation.json").write_text(json.dumps(
        {"judge_model": spec, "agreement": acc, "kappa": kappa, "n": len(results), "pairs": results},
        indent=2), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["validate"])
    ap.add_argument("--judge-model", default=DEFAULT_JUDGE)
    ap.add_argument("--daily-limit", type=int, default=450)
    ap.add_argument("--pause", type=float, default=4.5)
    a = ap.parse_args()
    validate(a.judge_model, a.daily_limit, a.pause)