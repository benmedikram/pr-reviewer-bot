import argparse
import asyncio

import requests

from reviewer.github_auth import get_installation_id_for_repo, get_installation_token
from reviewer.diff import parse_diff, filter_findings, annotate_diff
from reviewer.llm import get_findings
from reviewer.poster import fetch_diff, post_review, post_hello


def load_agents_md(installation_id: int, repo_full_name: str) -> str:
    token = get_installation_token(installation_id)
    url = f"https://api.github.com/repos/{repo_full_name}/contents/AGENTS.md"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github.raw"}
    resp = requests.get(url, headers=headers)
    resp.raise_for_status()
    return resp.text

def run_hello(repo: str, pr: int):
    installation_id = get_installation_id_for_repo(repo)
    post_hello(installation_id, repo, pr)
    print(f"Posted hello on {repo}#{pr}")

def run_review(repo: str, pr: int, dry_run: bool):
    """Week 1 path (REST + PyGithub). Kept until the MCP path is validated."""
    installation_id = get_installation_id_for_repo(repo)
    diff = fetch_diff(installation_id, repo, pr)
    agents_md = load_agents_md(installation_id, repo)

    annotated = annotate_diff(diff)
    findings = get_findings(agents_md, annotated, repo=repo, pr=pr)
    added_lines = parse_diff(diff)
    kept, dropped = filter_findings(findings, added_lines)

    if dropped:
        print(f"Dropped {len(dropped)} finding(s) outside the diff.")

    post_review(installation_id, repo, pr, kept, dry_run=dry_run)


async def _review_via_mcp(repo: str, pr: int, dry_run: bool):
    from reviewer.adapters import McpReader, PlaybookModel
    from reviewer.mcp_session import ReviewWriter, read_session, write_session
    from reviewer.pipeline import run_review as run_pipeline
    from reviewer.secrets_scan import GitleaksScanner

    installation_id = get_installation_id_for_repo(repo)
    token = get_installation_token(installation_id)
    agents_md = load_agents_md(installation_id, repo)
    scanner = GitleaksScanner()

    async with read_session(token) as rs:
        reader = McpReader(rs)
        model = PlaybookModel(agents_md, repo, pr, read_session=rs)
        title, body = await reader.get_pr(repo, pr)
        kwargs = dict(repo=repo, pr=pr, title=title, description=body, dry_run=dry_run)
        if dry_run:
            result = await run_pipeline(reader, None, model, scanner, **kwargs)
        else:
            async with write_session(token) as ws:
                result = await run_pipeline(reader, ReviewWriter(ws), model, scanner, **kwargs)
    print(f"Review finished: reason={result.reason} posted={result.posted} inline={result.inline}")


def run_review_mcp(repo: str, pr: int, dry_run: bool):
    asyncio.run(_review_via_mcp(repo, pr, dry_run))


def run_tools(session: str):
    from reviewer.mcp_session import read_session, write_session

    async def _go():
        import os
        token = os.environ.get("GITHUB_PERSONAL_ACCESS_TOKEN")
        if not token:
            raise SystemExit("Set GITHUB_PERSONAL_ACCESS_TOKEN to list tools.")
        s = (write_session if session == "write" else read_session)(token)
        async with s:
            for name in sorted(s.tool_names):
                print(name)

    asyncio.run(_go())


def main():
    parser = argparse.ArgumentParser(prog="reviewer")
    subparsers = parser.add_subparsers(dest="command", required=True)

    review = subparsers.add_parser("review")
    review.add_argument("--repo", required=True, help="owner/name, e.g. you/sandbox")
    review.add_argument("--pr", required=True, type=int)
    review.add_argument("--dry-run", action="store_true")
    review.add_argument("--mcp", action="store_true",
                        help="use the MCP read/write sessions and the Week 2 guardrails")

    hello = subparsers.add_parser("hello")
    hello.add_argument("--repo", required=True)
    hello.add_argument("--pr", required=True, type=int)

    tools = subparsers.add_parser("tools", help="list the MCP tools exposed to a session")
    tools.add_argument("--session", choices=["read", "write"], required=True)

    args = parser.parse_args()
    if args.command == "review":
        if args.mcp:
            run_review_mcp(args.repo, args.pr, args.dry_run)
        else:
            run_review(args.repo, args.pr, args.dry_run)
    elif args.command == "hello":
        run_hello(args.repo, args.pr)
    elif args.command == "tools":
        run_tools(args.session)


if __name__ == "__main__":
    main()
