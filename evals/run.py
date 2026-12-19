"""Runs one config N times over a PR set and writes evals/out/<config>/run<N>.json.
   python evals/run.py --config configs/bare.yaml --runs 3 [--set ablation] [--only id,id] [--limit N]
Resumable: finished PRs are skipped, model outputs are cached, and the run stops cleanly at the daily limit."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml
from dotenv import load_dotenv

load_dotenv()
os.environ.setdefault("REVIEWER_TRACE_DISABLED", "1")  # guard events are not sent to Langfuse during evals
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from evals.gemini_client import ApiError, Client, DailyLimitReached  # noqa: E402
from evals.repo_files import RepoFiles
from reviewer import guards  # noqa: E402
from reviewer.chunking import chunk_diff  # noqa: E402
from reviewer.diff import annotate_diff, filter_findings, parse_diff  # noqa: E402
from reviewer.skills import select_skills, skills_prompt  # noqa: E402

EVALS = ROOT / "evals"
MAX_CHARS = 6000


def resolve_ids(split, set_name, only="", limit=0, final=False):
    if set_name == "heldout" and not final:
        raise SystemExit("The held-out set is sealed until week 7. Pass --final to use it.")
    ids = list(split[set_name])
    if only:
        wanted = set(only.split(","))
        ids = [i for i in ids if i in wanted]
    return ids[:limit] if limit else ids


def parse_plain(out):
    try:
        data = json.loads(out["text"])
        return data if isinstance(data, list) else data.get("findings", [])
    except (ValueError, AttributeError):
        return None


def review_pr(pr, diff, playbook, use_skills, client, run, tools=False, files=None):
    """Same order as the bot: lock files dropped, big diffs skipped, one call per chunk, filter, guards.
    With tools=True each chunk goes through the bot's own tool loop (read_file), and falls back to one
    plain call when the loop gives no usable answer, as the bot does."""
    from reviewer import llm  # lazy: importing llm needs the Groq key
    from reviewer import llm_tools as T

    diff, _locks = guards.drop_lock_files(diff)
    base = {"id": pr["id"], "repo": pr["repo"], "known": len(pr["comments"])}
    if guards.is_too_large(diff):
        return {**base, "skipped": "too_large", "calls": 0, "kept": [], "posted": [], "dropped": [],
                "tokens_in": 0, "tokens_out": 0}
    extra = ""
    if use_skills:
        names = select_skills(diff)
        extra = skills_prompt(names, repo=pr["repo"], pr=0) if names else ""
    added = parse_diff(diff)
    kept, tin, tout, bad = [], 0, 0, 0
    reads = refused = plain_chunks = 0
    seen0 = client.stats["requests"] + client.stats["cached"]
    chunks = chunk_diff(diff, MAX_CHARS)
    for chunk in chunks:
        body = annotate_diff(chunk)
        prompt = (llm.GENERIC_TEMPLATE.format(diff=body) if playbook is None
                  else llm.PLAYBOOK_TEMPLATE.format(agents_md=playbook, diff=body)) + extra
        raw = None
        if tools and len(prompt) // 3 <= T.MAX_PROMPT_TOKENS_FOR_TOOLS:
            read = T.make_read_file(files.fetch, guards.ToolBudget())
            res = T.run_tool_loop(lambda m, t: client.chat(m, t, run), prompt + T.TOOL_HINT, read)
            tin, tout = tin + res.prompt_tokens, tout + res.completion_tokens
            reads, refused = reads + res.reads, refused + res.refused
            raw = T.parse_findings(res.final_text)
        if raw is None:
            if tools:
                plain_chunks += 1
            out = client.complete(prompt, run)
            usage = out.get("usage", {})
            tin, tout = tin + usage.get("prompt_tokens", 0), tout + usage.get("completion_tokens", 0)
            raw = parse_plain(out)
            if raw is None:
                bad += 1
                continue
        k, _dropped = filter_findings(llm._clean(raw), added)
        kept += k
    posted, dropped = guards.select_findings(kept)
    return {**base, "skipped": None, "calls": len(chunks), "bad_json": bad, "kept": kept,
            "posted": posted, "dropped": [reason for reason, _ in dropped],
            "tokens_in": tin, "tokens_out": tout, "tool_reads": reads, "tool_refused": refused,
            "plain_chunks": plain_chunks,
            "model_calls": client.stats["requests"] + client.stats["cached"] - seen0}


def git(*a):
    try:
        return subprocess.check_output(["git", *a], text=True, cwd=ROOT).strip()
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--set", default="")
    ap.add_argument("--only", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--final", action="store_true", help="allow the sealed held-out set (week 7)")
    ap.add_argument("--daily-limit", type=int, default=450)
    ap.add_argument("--pause", type=float, default=4.5)
    args = ap.parse_args()

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    split = json.loads((EVALS / "split.json").read_text(encoding="utf-8"))
    ids = resolve_ids(split, args.set or cfg.get("set", "ablation"), args.only, args.limit, args.final)
    prs = {p["id"]: p for p in json.loads((EVALS / "prs.json").read_text(encoding="utf-8"))}
    pb_path = ROOT / cfg["playbook"] if cfg.get("playbook") else None
    playbook = pb_path.read_text(encoding="utf-8") if pb_path else None

    client = Client(cfg["model"], EVALS / "cache", daily_limit=args.daily_limit, pause=args.pause,
                    temperature=cfg.get("temperature", 0))
    out_dir = EVALS / "out" / cfg["name"]
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "record.json").write_text(json.dumps({
        "config": cfg, "ids": ids, "date_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "bot_commit": git("rev-parse", "--short", "HEAD"),
        "playbook_sha256": hashlib.sha256(playbook.encode("utf-8")).hexdigest() if playbook else None,
        "max_chars": MAX_CHARS}, indent=2), encoding="utf-8")

    all_runs = []
    for run in range(1, args.runs + 1):
        path = out_dir / f"run{run}.json"
        done = {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))} if path.exists() else {}
        for pid in ids:
            if pid in done and "error" not in done[pid]:
                continue
            diff = (EVALS / "diffs" / f"{pid}.diff").read_text(encoding="utf-8")
            try:
                files = RepoFiles(prs[pid]["source_url"], EVALS / "cache") if cfg.get("tools") else None
                res = review_pr(prs[pid], diff, playbook, cfg.get("skills", False), client, run, tools=bool(cfg.get("tools")), files=files)
            except DailyLimitReached as e:
                path.write_text(json.dumps(list(done.values()), indent=2), encoding="utf-8")
                print(f"\nSTOPPED: {e}. Run the same command again to resume.")
                return 2
            except ApiError as e:
                res = {"id": pid, "error": str(e)}
            done[pid] = res
            path.write_text(json.dumps(list(done.values()), indent=2), encoding="utf-8")
            print(f"run{run} {pid:<20} calls={res.get('calls', '-')} posted={len(res.get('posted', []))} "
                  f"{res.get('skipped') or ' '.join(res.get('error', '').split())[:200]}")
        all_runs.append(done)

    print(f"\nModel requests this session: {client.stats['requests']} (cached: {client.stats['cached']}); "
          f"today: {client.requests_today()}/{args.daily_limit}")
    if len(all_runs) > 1:
        print("\nPosted findings per run (same = identical file:line set in every run):")
        for pid in ids:
            rows = [r.get(pid, {}) for r in all_runs]
            sets = [{(f["file"], f["line"]) for f in r.get("posted", [])} for r in rows]
            print(f"  {pid:<20} {[len(s) for s in sets]}  {'same' if all(s == sets[0] for s in sets) else 'DIFFERENT'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())