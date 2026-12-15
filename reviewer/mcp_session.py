"""Two MCP sessions to the official GitHub MCP server: read-only and write (2 tools)."""
from __future__ import annotations

import json
import os
from contextlib import AsyncExitStack

from .guards import ALLOWED_WRITE_TOOLS, GuardViolation, assert_safe_event, trace_event

IMAGE = "ghcr.io/github/github-mcp-server"
READ_TOOLSETS = "pull_requests,repos"
# Method names confirmed by the lab (enum of pull_request_review_write).
REVIEW_CREATE_METHOD = "create"
REVIEW_SUBMIT_METHOD = "submit_pending"


def docker_args(*server_args: str) -> list[str]:
    return ["run", "-i", "--rm", "-e", "GITHUB_PERSONAL_ACCESS_TOKEN", IMAGE, "stdio", *server_args]


class McpSession:
    """One server process. `allowed` is a client-side allow-list (defence in depth)."""

    def __init__(self, token: str, server_args: list[str], allowed: set[str] | None = None):
        self.token = token
        self.server_args = server_args
        self.allowed = allowed
        self._stack = AsyncExitStack()
        self._session = None
        self.tool_names: list[str] = []

    async def __aenter__(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import get_default_environment, stdio_client

        params = StdioServerParameters(
            command="docker",
            args=docker_args(*self.server_args),
            env={**get_default_environment(), "GITHUB_PERSONAL_ACCESS_TOKEN": self.token},
        )
        read, write = await self._stack.enter_async_context(stdio_client(params))
        self._session = await self._stack.enter_async_context(ClientSession(read, write))
        await self._session.initialize()
        listed = await self._session.list_tools()
        names = [t.name for t in listed.tools]
        self.tool_names = [n for n in names if self.allowed is None or n in self.allowed]
        return self

    async def __aexit__(self, *exc):
        await self._stack.aclose()

    async def call(self, tool: str, arguments: dict, resources_only: bool = False):
        if tool not in self.tool_names:
            trace_event("guard:tool_not_exposed", tool=tool)
            raise GuardViolation(f"tool {tool!r} is not exposed in this session")
        result = await self._session.call_tool(tool, arguments)
        if _is_error(result):
            raise RuntimeError(f"MCP tool {tool} failed: {_text(result)[:300]}")
        if resources_only:
            # get_file_contents: the file itself is an embedded resource; the text item
            # is only a notice ("successfully downloaded ...") that must not be mixed in.
            body = _resource_text(result)
            if body is not None:
                return body
        return _text(result)


def _is_error(result) -> bool:
    # mcp 2.x: is_error ; mcp 1.x: isError
    return bool(getattr(result, "is_error", getattr(result, "isError", False)))


def _resource_text(result):
    parts = [
        c.resource.text
        for c in result.content
        if getattr(getattr(c, "resource", None), "text", None) is not None
    ]
    return "".join(parts) if parts else None


def _text(result) -> str:
    return "".join(getattr(c, "text", "") for c in result.content)


def read_session(token: str) -> McpSession:
    return McpSession(token, ["--read-only", f"--toolsets={READ_TOOLSETS}"])


def write_session(token: str) -> McpSession:
    return McpSession(
        token,
        # Lab result: --tools is additive; toolset "users" is the smallest (+1 harmless tool),
        # the client-side allow-list removes it so exactly 2 tools remain.
        ["--toolsets=users", f"--tools={','.join(sorted(ALLOWED_WRITE_TOOLS))}"],
        allowed=set(ALLOWED_WRITE_TOOLS),
    )


class ReviewWriter:
    """The only way to write. The gate runs BEFORE anything reaches MCP."""

    def __init__(self, session):
        self.session = session

    async def post_review(self, repo: str, pr: int, inline: list[dict], body: str, event: str = "COMMENT"):
        assert_safe_event(event)
        owner, name = repo.split("/", 1)
        base = {"owner": owner, "repo": name, "pullNumber": pr}
        await self.session.call("pull_request_review_write", {**base, "method": REVIEW_CREATE_METHOD})
        for f in inline:
            await self.session.call(
                "add_comment_to_pending_review",
                {
                    **base,
                    "path": f["file"],
                    "line": f["line"],
                    "side": "RIGHT",
                    "subjectType": "LINE",
                    "body": f"{f['severity'].upper()} (confidence {f['confidence']:.2f}): {f['message']}",
                },
            )
        await self.session.call(
            "pull_request_review_write",
            {**base, "method": REVIEW_SUBMIT_METHOD, "event": "COMMENT", "body": body},
        )
