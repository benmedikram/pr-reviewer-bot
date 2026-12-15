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


class McpFileFetcher:
    """Synchronous file reader for worker threads: runs the MCP call on the main event loop."""

    def __init__(self, session, repo: str, pr: int, loop):
        self.session, self.repo, self.pr, self.loop = session, repo, pr, loop

    def __call__(self, path: str) -> str:
        owner, name = self.repo.split("/", 1)
        coro = self.session.call("get_file_contents", {
            "owner": owner, "repo": name, "path": path, "ref": f"refs/pull/{self.pr}/head",
        }, resources_only=True)
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout=60)


class PlaybookModel:
    """Wraps llm.get_findings. llm is imported lazily: importing it needs the Groq key.
    With read_session, the model may read files around the change (8 calls max)."""

    def __init__(self, agents_md: str, repo: str, pr: int, read_session=None):
        self.agents_md, self.repo, self.pr = agents_md, repo, pr
        self.read_session = read_session

    async def review(self, diff: str, title: str, body: str) -> list[dict]:
        from .diff import annotate_diff, filter_findings, parse_diff
        import os

        from .guards import ToolBudget
        from .llm import get_findings
        from .llm_tools import get_findings_with_tools, make_read_file

        annotated = annotate_diff(diff)
        extra = build_extra_prompt(diff, title, body, self.repo, self.pr)
        if self.read_session is not None and os.environ.get("REVIEWER_TOOLS", "1") != "0":
            fetch = McpFileFetcher(self.read_session, self.repo, self.pr, asyncio.get_running_loop())
            read_file = make_read_file(fetch, ToolBudget())
            findings = await asyncio.to_thread(
                get_findings_with_tools, self.agents_md, annotated, read_file,
                repo=self.repo, pr=self.pr, pr_text=extra,
            )
        else:
            findings = await asyncio.to_thread(
                get_findings, self.agents_md, annotated, repo=self.repo, pr=self.pr, pr_text=extra,
            )
        kept, dropped = filter_findings(findings, parse_diff(diff))
        if dropped:
            trace_event("guard:findings_outside_diff", count=len(dropped))
        return kept
