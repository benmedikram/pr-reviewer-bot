"""Review with a read_file tool: at most 8 reads, a token budget, and a fallback to one plain call."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .guards import GuardViolation, ToolBudget, safe_repo_path, trace_event

READ_FILE_TOOL = {
    "type": "function",
    "function": {
        "name": "read_file",
        "description": (
            "Read lines of a file as it is at the head of the pull request, to check the code "
            "around a change. Use it only when it helps verify a finding. At most 8 calls per review."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Repository path, e.g. src/click/utils.py"},
                "start_line": {"type": "integer", "description": "First line (default 1)"},
                "end_line": {"type": "integer", "description": "Last line (at most 150 lines are returned)"},
            },
            "required": ["path"],
        },
    },
}

TOOL_HINT = (
    "\nYou can call read_file (at most 8 times) to read code around a change before answering. "
    "When you are done, reply with the final JSON object only, without calling any tool.\n"
)

TOKEN_LIMIT = 7000          # Groq free tier: 8000 tokens per minute per request
PER_READ_TOKENS = 1000      # worst case for one read_file result (4000 characters)
MAX_PROMPT_TOKENS_FOR_TOOLS = 5500
MAX_TURNS = 6


def make_read_file(fetch, budget: ToolBudget, max_lines: int = 150, max_chars: int = 4000):
    """fetch(path) -> full file text. Returns a read_file(path, start_line, end_line) tool."""

    def read_file(path, start_line=1, end_line=None):
        budget.take()
        safe = safe_repo_path(path)
        start = max(int(start_line or 1), 1)
        last = start + max_lines - 1
        end = min(int(end_line), last) if end_line else last
        lines = fetch(safe).splitlines()[start - 1:end]
        out = "\n".join(f"{i} {line}" for i, line in enumerate(lines, start))
        if len(out) > max_chars:
            out = out[:max_chars] + "\n[truncated]"
        return out or "(no lines in that range)"

    return read_file


def parse_findings(text):
    """Return the findings list from the model's final answer, or None if it is not usable."""
    if not text:
        return None
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data = json.loads(t)
    except ValueError:
        m = re.search(r"\{.*\}", t, re.S)
        if not m:
            return None
        try:
            data = json.loads(m.group(0))
        except ValueError:
            return None
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("findings"), list):
        return data["findings"]
    return None


@dataclass
class LoopResult:
    final_text: str | None
    reads: int
    refused: int
    stopped: str            # "answered" or "max_turns"
    prompt_tokens: int
    completion_tokens: int


def _assistant_message(msg) -> dict:
    return {
        "role": "assistant",
        "content": msg.content or "",
        "tool_calls": [
            {"id": tc.id, "type": "function",
             "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
            for tc in msg.tool_calls
        ],
    }


def run_tool_loop(chat, prompt: str, read_file, *, token_limit: int = TOKEN_LIMIT,
                  per_read_tokens: int = PER_READ_TOKENS, max_turns: int = MAX_TURNS) -> LoopResult:
    """chat(messages, tools) -> response. The loop ends when the model answers without a tool call."""
    messages = [{"role": "user", "content": prompt}]
    reads = refused = total_in = total_out = last_prompt = 0
    for _ in range(max_turns):
        resp = chat(messages, [READ_FILE_TOOL])
        usage = getattr(resp, "usage", None)
        if usage:
            last_prompt = usage.prompt_tokens
            total_in += usage.prompt_tokens
            total_out += usage.completion_tokens
        msg = resp.choices[0].message
        calls = getattr(msg, "tool_calls", None) or []
        if not calls:
            return LoopResult(msg.content, reads, refused, "answered", total_in, total_out)
        messages.append(_assistant_message(msg))
        accepted = 0
        for tc in calls:
            if last_prompt + per_read_tokens * (accepted + 1) > token_limit:
                content = "REFUSED: token budget reached. Answer now with the final JSON object."
                refused += 1
                trace_event("guard:token_budget_reached", used=last_prompt)
            else:
                try:
                    raw = json.loads(tc.function.arguments or "{}")
                    args = {k: raw[k] for k in ("path", "start_line", "end_line") if k in raw}
                    content = read_file(**args)
                    reads += 1
                    accepted += 1
                except GuardViolation as e:
                    content = f"REFUSED: {e}"
                    refused += 1
                except Exception as e:  # bad arguments, file not found, MCP error
                    content = "ERROR: this file could not be read."
                    refused += 1
                    trace_event("guard:read_failed", error=type(e).__name__)
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": content})
    return LoopResult(None, reads, refused, "max_turns", total_in, total_out)


def get_findings_with_tools(agents_md, diff: str, read_file, repo: str = "", pr: int = 0,
                            pr_text: str = "") -> list[dict]:
    """Same output as llm.get_findings. Falls back to it when tools cannot be used."""
    from . import llm

    prompt = llm.PLAYBOOK_TEMPLATE.format(agents_md=agents_md, diff=diff) + TOOL_HINT + pr_text
    findings = None
    if len(prompt) // 3 <= MAX_PROMPT_TOKENS_FOR_TOOLS:
        try:
            findings = _run_with_observation(llm, prompt, read_file, repo, pr)
        except Exception as e:
            trace_event("guard:tool_loop_failed", error=type(e).__name__, repo=repo, pr=pr)
    else:
        trace_event("guard:tools_skipped_prompt_too_large", repo=repo, pr=pr)
    if findings is None:
        return llm.get_findings(agents_md, diff, repo=repo, pr=pr, pr_text=pr_text)
    return llm._clean(findings)


def _run_with_observation(llm, prompt, read_file, repo, pr):
    def chat(messages, tools):
        return llm.client.chat.completions.create(
            model=llm.MODEL_NAME, messages=messages, tools=tools,
            tool_choice="auto", temperature=llm.TEMPERATURE,
        )

    with llm.langfuse.start_as_current_observation(
        as_type="generation", name="pr-review", model=llm.MODEL_NAME, input=prompt,
        metadata={"repo": repo, "pr": pr, "prompt_version": "playbook-v2+prtext+tools"},
    ) as generation:
        result = run_tool_loop(chat, prompt, read_file)
        findings = parse_findings(result.final_text)
        in_cost = result.prompt_tokens / 1_000_000 * llm.PRICE_PER_MILLION_INPUT
        out_cost = result.completion_tokens / 1_000_000 * llm.PRICE_PER_MILLION_OUTPUT
        llm.USAGE["calls"] += 1
        llm.USAGE["input_tokens"] += result.prompt_tokens
        llm.USAGE["output_tokens"] += result.completion_tokens
        generation.update(
            output=result.final_text or "FAILED: no final answer",
            usage_details={"input": result.prompt_tokens, "output": result.completion_tokens,
                           "total": result.prompt_tokens + result.completion_tokens},
            cost_details={"input": round(in_cost, 6), "output": round(out_cost, 6),
                          "total": round(in_cost + out_cost, 6)},
            metadata={"tool_reads": result.reads, "tool_refused": result.refused,
                      "stopped": result.stopped, "parsed": findings is not None},
        )
        llm.langfuse.flush()
    return findings
