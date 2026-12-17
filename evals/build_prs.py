# Builds evals/prs.json (candidates) and evals/prs_excluded.json from the five official
# Martian golden-comment files. Nothing is copied by hand. Usage:
#   python evals/build_prs.py <path to offline/golden_comments>
import json
import re
import sys
from pathlib import Path

SRC = Path(sys.argv[1])
HERE = Path(__file__).parent

# file name -> (short id prefix, upstream repo)
FILES = {
    "sentry": ("sentry", "getsentry/sentry"),
    "grafana": ("grafana", "grafana/grafana"),
    "cal_dot_com": ("calcom", "calcom/cal.com"),
    "discourse": ("discourse", "discourse/discourse"),
    "keycloak": ("keycloak", "keycloak/keycloak"),
}
# Checked by hand in week 1 (see EXCLUSIONS.md): the reference comments do not match the PR.
MANUAL_EXCLUSIONS = {
    ("sentry", 92393): "Reference comments describe OptimizedCursorPaginator, absent from the PR diff (see EXCLUSIONS.md)",
}
PR_RE = re.compile(r"https://github\.com/([^/]+/[^/]+)/pull/(\d+)")
COMMIT_RE = re.compile(r"https://github\.com/([^/]+/[^/]+)/commit/([0-9a-f]{40})")

kept, excluded = [], []
for fname, (short, repo) in FILES.items():
    entries = json.loads((SRC / f"{fname}.json").read_text(encoding="utf-8"))
    for idx, e in enumerate(entries, 1):
        source = e.get("original_url") or e["url"]
        base = {"title": e["pr_title"], "repo": repo, "source_url": source,
                "mirror_url": e["url"] if e.get("original_url") else None,
                "dataset_note": e.get("az_comment"), "comments": e["comments"]}
        m_pr, m_commit = PR_RE.fullmatch(source), COMMIT_RE.fullmatch(source)
        if m_pr and m_pr.group(1).lower() == repo:
            ref = int(m_pr.group(2))
            item = {"id": f"{short}-{ref}", "kind": "pr", "ref": ref, **base}
        elif m_commit and m_commit.group(1).lower() == repo:
            ref = m_commit.group(2)
            item = {"id": f"{short}-{ref[:8]}", "kind": "commit", "ref": ref, **base}
        else:
            excluded.append({"id": f"{short}-entry{idx}", "reason": "no real upstream PR or commit", **base})
            continue
        reason = MANUAL_EXCLUSIONS.get((short, item["ref"]))
        if reason:
            excluded.append({**item, "reason": reason})
        else:
            kept.append(item)

(HERE / "prs.json").write_text(json.dumps(kept, indent=2, ensure_ascii=False), encoding="utf-8")
(HERE / "prs_excluded.json").write_text(json.dumps(excluded, indent=2, ensure_ascii=False), encoding="utf-8")

print("repo        PRs  reference issues")
for short, repo in FILES.values():
    rows = [k for k in kept if k["repo"] == repo]
    print(f"{short:<10} {len(rows):4d}  {sum(len(k['comments']) for k in rows):4d}")
print(f"TOTAL      {len(kept):4d}  {sum(len(k['comments']) for k in kept):4d}")
print(f"Excluded: {len(excluded)} entries")