"""Glue between the pure pipeline and the existing bot code (diff.py, llm.py)."""
from __future__ import annotations

import asyncio
import json

from .guards import trace_event


class McpReader:
    """Read-only access to a PR through the MCP read session."""

    def __init__(self, session):
        self.session = session

    @staticmethod
    def _args(repo: str, pr: int, method: str) -> dict:
        owner, name = repo.split("/", 1)
        return {"owner": owner, "repo": name, "pullNumber": pr, "method": method}

    async def get_diff(self, repo: str, pr: int) -> str:
        return await self.session.call("pull_request_read", self._args(repo, pr, "get_diff"))

    async def get_pr(self, repo: str, pr: int) -> tuple[str, str]:
        raw = await self.session.call("pull_request_read", self._args(repo, pr, "get"))
        data = json.loads(raw)
        return str(data.get("title") or ""), str(data.get("body") or "")


def build_extra_prompt(diff: str, title: str, body: str, repo: str = "", pr: int = 0) -> str:
    """Skills (instructions) first, then the PR text (untrusted data) last."""
    from .guards import wrap_pr_text
    from .skills import select_skills, skills_prompt

    return skills_prompt(select_skills(diff), repo=repo, pr=pr) + wrap_pr_text(title, body)


class PlaybookModel:
    """Wraps llm.get_findings. llm is imported lazily: importing it needs the Groq key."""

    def __init__(self, agents_md: str, repo: str, pr: int):
        self.agents_md, self.repo, self.pr = agents_md, repo, pr

    async def review(self, diff: str, title: str, body: str) -> list[dict]:
        from .diff import annotate_diff, filter_findings, parse_diff
        from .llm import get_findings

        findings = await asyncio.to_thread(
            get_findings, self.agents_md, annotate_diff(diff),
            repo=self.repo, pr=self.pr,
            pr_text=build_extra_prompt(diff, title, body, self.repo, self.pr),
        )
        kept, dropped = filter_findings(findings, parse_diff(diff))
        if dropped:
            trace_event("guard:findings_outside_diff", count=len(dropped))
        return kept
