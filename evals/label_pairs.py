"""Interactive labelling of evals/judge_pairs.csv with an AI draft that you verify.
   python evals/label_pairs.py
Enter = accept the draft, y or n = your own decision, q = save and quit.
Pairs listed under _check_carefully require an explicit y or n."""
import csv
import json
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from evals.judge import read_pairs  # noqa: E402

PATH = Path(__file__).parent / "judge_pairs.csv"
FIELDS = ["pair_id", "pr", "finding_location", "finding", "known_issue", "human_same"]
sys.stdout.reconfigure(errors="replace")
DRAFT = json.loads((PATH.parent / "judge_pairs_draft.json").read_text(encoding="utf-8"))
CAREFUL = set(DRAFT.pop("_check_carefully", []))


def save(rows):
    with open(PATH, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, delimiter=";", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def wrap(text):
    return textwrap.fill(text, 100, initial_indent="  ", subsequent_indent="  ")


rows = read_pairs(PATH)
todo = [r for r in rows if (r["human_same"] or "").strip().lower() not in ("y", "n")]
print(f"{len(rows) - len(todo)} already labelled, {len(todo)} to go.")
kept = overridden = 0
for r in todo:
    label, reason = DRAFT[r["pair_id"]]
    careful = r["pair_id"] in CAREFUL
    print("\n" + "=" * 100)
    print(f"{r['pair_id']}  ({rows.index(r) + 1}/{len(rows)})   PR {r['pr']}   {r['finding_location']}")
    print("\nBOT FINDING:\n" + wrap(r["finding"]))
    print("\nKNOWN ISSUE:\n" + wrap(r["known_issue"]))
    print(f"\nAI DRAFT: {label.upper()}  ({reason})" + ("   <-- CHECK CAREFULLY" if careful else ""))
    while True:
        ans = input("Your answer (Enter = accept, y/n, q) > ").strip().lower()[:1]
        if ans == "" and careful:
            print("This pair needs an explicit y or n.")
            continue
        ans = ans or label
        if ans in ("y", "n"):
            r["human_same"] = ans
            kept += ans == label
            overridden += ans != label
            save(rows)
            break
        if ans == "q":
            save(rows)
            sys.exit(f"Saved. This session: draft kept {kept}, overridden {overridden}. Run again to resume.")
        print("Please answer y, n, q or press Enter.")
print(f"\nDone. This session: draft kept {kept}, overridden {overridden}.")