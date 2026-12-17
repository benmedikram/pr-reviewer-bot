# For every reference comment in evals/prs.json, looks for the identifiers it names
# (backticked, snake_case, CamelCase, name() calls) inside the PR's real diff.
# A comment that names identifiers but hits none of them is listed for manual review.
# Usage: python evals/check_labels_all.py
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
IDENT = re.compile(r"`([^`\n]{3,60})`|\b([A-Za-z_][A-Za-z0-9_]*(?:_[A-Za-z0-9]+|[a-z][A-Z][A-Za-z0-9]*))\b")
STOP = {"e.g", "i.e"}


def identifiers(text):
    found = set()
    for quoted, bare in IDENT.findall(text):
        tok = (quoted or bare).strip()
        tok = re.sub(r"\(.*\)$", "", tok)  # foo() -> foo
        if len(tok) >= 4 and tok.lower() not in STOP and " " not in tok:
            found.add(tok)
    return found


total = suspect = no_ident = 0
print(f"{'PR':<20}{'hit':>4}{'/ident':>8}{'/total':>8}")
suspects = []
for pr in json.loads((HERE / "prs.json").read_text(encoding="utf-8")):
    diff = (HERE / "diffs" / f"{pr['id']}.diff").read_text(encoding="utf-8")
    hit = with_ident = 0
    for i, c in enumerate(pr["comments"], 1):
        ids = identifiers(c["comment"])
        if not ids:
            no_ident += 1
            continue
        with_ident += 1
        if any(t in diff for t in ids):
            hit += 1
        else:
            suspect += 1
            suspects.append((pr["id"], i, sorted(ids)[:4], c["comment"][:150]))
    total += len(pr["comments"])
    flag = "   <-- NO HIT AT ALL" if with_ident and hit == 0 else ""
    print(f"{pr['id']:<20}{hit:>4}{with_ident:>8}{len(pr['comments']):>8}{flag}")

print(f"\nComments: {total}; without identifiers (cannot be checked): {no_ident}; "
      f"with identifiers but no hit: {suspect}")
for pid, i, ids, text in suspects:
    print(f"\n[{pid} #{i}] ids={ids}\n  {text}")