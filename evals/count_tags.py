import collections
import csv
from pathlib import Path

E = Path(__file__).resolve().parent
ALLOWED = {
    "error_wrong.csv": {"speculative", "style", "misread", "valid_extra", "duplicate"},
    "error_misses.csv": {"silent", "cross_file", "subtle", "wrong_nearby", "suppressed"},
}
for name, allowed in ALLOWED.items():
    text = (E / name).read_text(encoding="utf-8-sig")
    delim = ";" if ";" in text.splitlines()[0] else ","
    rows = list(csv.DictReader(text.splitlines(), delimiter=delim))
    counts = collections.Counter((r["cause"] or "(empty)").strip().lower() for r in rows)
    print(f"\n{name}: {len(rows)} rows")
    for tag, n in counts.most_common():
        print(f"  {tag}: {n}" + ("" if tag in allowed else "   <-- unknown code"))