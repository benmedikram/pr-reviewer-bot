# Lists every entry of the Martian golden-comment files: title, URLs, number of reference comments.
import json
import sys
from pathlib import Path

SRC = Path(sys.argv[1])  # .../offline/golden_comments
for f in sorted(SRC.glob("*.json")):
    entries = json.loads(f.read_text(encoding="utf-8"))
    print(f"\n=== {f.name} ({len(entries)} entries)")
    print("keys of first entry:", sorted(entries[0].keys()))
    for i, e in enumerate(entries, 1):
        url = e.get("url", "")
        orig = e.get("original_url", "")
        note = e.get("az_comment", "")
        print(f"{i:2d}. {e['pr_title'][:60]!r}")
        print(f"    url={url}")
        if orig:
            print(f"    original_url={orig}")
        if note:
            print(f"    note={note[:100]!r}")
        print(f"    comments={len(e['comments'])}")