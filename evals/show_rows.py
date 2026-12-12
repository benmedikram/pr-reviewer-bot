# evals/show_rows.py
# Usage: python evals/show_rows.py <csv> <all|id,id,...> [context] [output file]
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from evals.run_baseline import fetch_public_diff
from reviewer.diff import annotate_diff

rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8-sig")))
wanted = None if sys.argv[2] == "all" else {int(x) for x in sys.argv[2].split(",")}
ctx = int(sys.argv[3]) if len(sys.argv) > 3 else 4
out_path = sys.argv[4] if len(sys.argv) > 4 else None


def numbered(pr, path):
    parts, cur = [], []
    for l in fetch_public_diff("getsentry/sentry", pr).splitlines(keepends=True):
        if l.startswith("diff --git") and cur:
            parts.append("".join(cur))
            cur = []
        cur.append(l)
    parts.append("".join(cur))
    for p in parts:
        if p.splitlines()[0].split(" b/")[-1] == path:
            return annotate_diff(p).splitlines()
    return []


lines = []
for r in rows:
    i = int(r["id"])
    if wanted and i not in wanted:
        continue
    lines.append(f"\n=== row {i} | PR {r['pr']} | {r['file']}:{r['line']} | {r['finding'][:110]}")
    shown = False
    for text in numbered(int(r["pr"]), r["file"]):
        head = text[:6].strip()
        if head.isdigit() and abs(int(head) - int(r["line"])) <= ctx:
            lines.append(text)
            shown = True
    if not shown:
        lines.append("   (this line is not in the diff of that file)")

if out_path:
    Path(out_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(rows) if wanted is None else len(wanted)} rows written to {out_path}")
else:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("\n".join(lines))