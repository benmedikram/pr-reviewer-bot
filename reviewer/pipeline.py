from __future__ import annotations

from dataclasses import dataclass

from .guards import (
    drop_lock_files, is_too_large, select_findings, split_diff_files,
    summary_body, trace_event,
)


@dataclass
class ReviewResult:
    posted: bool
    inline: int
    reason: str  # "reviewed", "secret", "too_large", "empty", "no_findings"


def _secret_notice(hits) -> str:
    rules = sorted({h.rule for h in hits})
    files = sorted({h.file for h in hits if h.file})
    return (
        "A possible secret was detected in this pull request "
        f"(rules: {', '.join(rules)}; files: {', '.join(files) or 'description'}). "
        "The content was not sent to the model, and no review was produced. "
        "Rotate the credential if it is real."
    )


async def run_review(
    gh_read,            # async: get_diff(repo, pr) -> str
    writer,             # ReviewWriter-like: async post_review(repo, pr, inline, body, event)
    model,              # async: review(diff=, title=, body=) -> list[dict]
    scanner,            # scan_text(name, text) -> list[Hit]
    *,
    repo: str,
    pr: int,
    title: str,
    description: str,
    dry_run: bool = False,
) -> ReviewResult:
    diff = await gh_read.get_diff(repo, pr)
    diff, _skipped = drop_lock_files(diff)
    if not diff.strip():
        return ReviewResult(False, 0, "empty")

    # 1. secrets: nothing is sent to the model if a secret is found
    hits = []
    for path, text in split_diff_files(diff):
        hits += scanner.scan_text(path, text)
    hits += scanner.scan_text("", f"{title}\n{description}")
    if hits:
        trace_event("guard:secret_found", count=len(hits), rules=sorted({h.rule for h in hits}))
        if not dry_run:
            await writer.post_review(repo, pr, [], _secret_notice(hits), event="COMMENT")
        return ReviewResult(True, 0, "secret")

    # 2. size: summary only
    if is_too_large(diff):
        trace_event("guard:diff_too_large")
        if not dry_run:
            await writer.post_review(repo, pr, [], summary_body(diff), event="COMMENT")
        return ReviewResult(True, 0, "too_large")

    # 3. model (the PR text is data, never instructions: see the prompt in llm.py)
    raw = await model.review(diff=diff, title=title, body=description)

    # 4. findings: malformed / low confidence dropped, top 5 kept
    kept, dropped = select_findings(raw)

    if not kept:  # same behaviour as Week 1: nothing to say, nothing posted
        return ReviewResult(False, 0, "no_findings")
    if dry_run:
        for f in kept:
            print(f"[dry-run] {f['file']}:{f['line']} ({f['severity']}, conf={f['confidence']:.2f}) {f['message']}")
        return ReviewResult(False, len(kept), "reviewed")

    # 5. the event is hard-coded here; the writer re-checks it before MCP
    body = "Automated review by pr-reviewer-bot."
    if dropped:
        body += f" {len(dropped)} finding(s) were filtered out (low confidence, malformed or over the limit)."
    await writer.post_review(repo, pr, kept, body, event="COMMENT")
    return ReviewResult(True, len(kept), "reviewed")
