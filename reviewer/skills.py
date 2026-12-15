"""Skills: SKILL.md folders, loaded on demand and logged."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .guards import split_diff_files, trace_event

SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"

SECURITY_PATTERN = re.compile(
    r"(?i)(password|passwd|secret|token|api[_-]?key|\bauth|subprocess|os\.system|shell\s*=\s*True"
    r"|\beval\(|\bexec\(|pickle|yaml\.load|\.execute\(|\bselect\s|\binsert\s|\bopen\(|requests\.|urlopen)"
)
TEST_PATH = re.compile(r"(^|/)(tests?|testing)/|(^|/)test_[^/]*\.py$|_test\.py$")


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    body: str


def parse_skill(text: str) -> Skill:
    text = text.replace("\r\n", "\n")
    m = re.match(r"---\s*\n(.*?)\n---\s*\n(.*)\Z", text, re.S)
    if not m:
        raise ValueError("SKILL.md must start with a frontmatter block")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    if not meta.get("name") or not meta.get("description"):
        raise ValueError("SKILL.md frontmatter needs name and description")
    return Skill(meta["name"], meta["description"], m.group(2).strip())


def load_skill(name: str, root: Path = SKILLS_DIR) -> Skill:
    skill = parse_skill((root / name / "SKILL.md").read_text(encoding="utf-8"))
    if skill.name != name:
        raise ValueError(f"skill folder {name!r} declares name {skill.name!r}")
    return skill


def select_skills(diff: str) -> list[str]:
    chosen: list[str] = []
    added = "\n".join(l for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))
    if SECURITY_PATTERN.search(added):
        chosen.append("security-review")
    files = [p for p, _ in split_diff_files(diff) if p]
    source = [p for p in files if p.endswith(".py") and not TEST_PATH.search(p)]
    tests = [p for p in files if TEST_PATH.search(p)]
    if source and not tests:
        chosen.append("test-gap")
    return chosen


def skills_prompt(names: list[str], repo: str = "", pr: int = 0, root: Path = SKILLS_DIR) -> str:
    parts = []
    for name in names:
        skill = load_skill(name, root)
        trace_event("skill_loaded", skill=skill.name, repo=repo, pr=pr)
        parts.append(f"## Skill: {skill.name}\n{skill.body}")
    if not parts:
        return ""
    return "\n# Extra review skills (follow them in addition to the playbook)\n" + "\n\n".join(parts) + "\n"
