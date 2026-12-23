"""Add the 5 seeded PRs (benmedikram/click #13-#17) to the dataset. Safe to rerun.
Rerun it after build_prs.py, which rebuilds prs.json from the Martian files only."""
import hashlib
import json
import os
import urllib.request
from pathlib import Path

EVALS = Path(__file__).resolve().parent
REPO = "benmedikram/click"
FIRST_PR = 13  # seeded-1 -> PR 13 ... seeded-5 -> PR 17


def api(url, accept):
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {os.environ['GITHUB_PERSONAL_ACCESS_TOKEN']}",
        "Accept": accept, "User-Agent": "pr-reviewer-evals"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8")


def main():
    known = json.loads((EVALS / "seeded" / "known.json").read_text("utf-8"))
    prs_path, man_path, split_path = (EVALS / "prs.json", EVALS / "diff_manifest.json",
                                      EVALS / "split.json")
    prs = json.loads(prs_path.read_text("utf-8"))
    manifest = json.loads(man_path.read_text("utf-8"))
    ref_is_int = isinstance(prs[0]["ref"], int)
    comments_are_str = isinstance(prs[0]["comments"][0], str)
    prs = [p for p in prs if not p["id"].startswith("seeded-")]
    ids = []
    for n in range(1, 6):
        sid, number = f"seeded-{n}", FIRST_PR + n - 1
        meta = json.loads(api(f"https://api.github.com/repos/{REPO}/pulls/{number}",
                              "application/vnd.github+json"))
        assert meta["head"]["ref"] == sid, f"PR {number} is {meta['head']['ref']}, expected {sid}"
        assert meta["base"]["repo"]["full_name"] == REPO, f"PR {number} base is not {REPO}"
        diff = api(f"https://api.github.com/repos/{REPO}/pulls/{number}",
                   "application/vnd.github.v3.diff")
        (EVALS / "diffs" / f"{sid}.diff").write_text(diff, encoding="utf-8")
        lines = diff.splitlines()
        added = sum(1 for x in lines if x.startswith("+") and not x.startswith("+++"))
        removed = sum(1 for x in lines if x.startswith("-") and not x.startswith("---"))
        entry = {"status": "ok", "files": sum(1 for x in lines if x.startswith("diff --git")),
                 "added": added, "removed": removed, "changed": added + removed,
                 "sha256": hashlib.sha256(diff.encode("utf-8")).hexdigest()}
        if isinstance(manifest, dict):
            manifest[sid] = entry
        else:
            manifest = [m for m in manifest if m.get("id") != sid] + [{"id": sid, **entry}]
        comments = [c["comment"] if comments_are_str else c for c in known[sid]["known"]]
        prs.append({"id": sid, "kind": "pr", "ref": number if ref_is_int else str(number),
                    "repo": REPO, "source_url": f"https://github.com/{REPO}/pull/{number}",
                    "mirror_url": None, "title": meta["title"], "comments": comments})
        ids.append(sid)
        print(f"{sid}: PR {number}, {entry['files']} file(s), +{added}/-{removed}, "
              f"{len(comments)} known issue(s)")
    prs_path.write_text(json.dumps(prs, indent=2, ensure_ascii=False), encoding="utf-8")
    man_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    split = json.loads(split_path.read_text("utf-8"))
    split["seeded"] = ids  # dev, heldout and ablation are left untouched
    split_path.write_text(json.dumps(split, indent=2), encoding="utf-8")
    print(f"prs.json now has {len(prs)} PRs; split.json has a new 'seeded' set")


if __name__ == "__main__":
    main()