import json
from types import SimpleNamespace as NS

import pytest

from reviewer import llm_tools
from reviewer.guards import GuardViolation, ToolBudget
from reviewer.llm_tools import make_read_file, parse_findings, run_tool_loop


def call(i, path="src/a.py", **extra):
    return NS(id=f"c{i}", function=NS(name="read_file", arguments=json.dumps({"path": path, **extra})))


def resp(content=None, calls=None, prompt_tokens=1000):
    return NS(choices=[NS(message=NS(content=content, tool_calls=calls or []))],
              usage=NS(prompt_tokens=prompt_tokens, completion_tokens=50))


class FakeChat:
    def __init__(self, responses):
        self.responses, self.n = list(responses), 0

    def __call__(self, messages, tools):
        self.n += 1
        return self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]


def reader(budget=None, text="a\nb\nc\n"):
    return make_read_file(lambda path: text, budget or ToolBudget())


def test_answer_without_tools_makes_no_reads():
    chat = FakeChat([resp('{"findings": []}')])
    r = run_tool_loop(chat, "p", reader())
    assert r.stopped == "answered" and r.reads == 0 and chat.n == 1


def test_at_most_eight_reads_even_when_the_model_asks_for_more():
    reads = []
    budget = ToolBudget()
    base = make_read_file(lambda p: "x\n", budget)

    def counting(**kw):
        out = base(**kw)      # raises when the budget is exhausted
        reads.append(kw)      # so only successful reads are counted
        return out

    chat = FakeChat([resp(calls=[call(i) for i in range(6)]),
                     resp(calls=[call(i) for i in range(6, 12)]),
                     resp('{"findings": []}')])
    r = run_tool_loop(chat, "p", counting, token_limit=10**9)
    assert r.reads == 8 and r.refused == 4 and len(reads) == 8
    assert r.stopped == "answered"


def test_token_budget_refuses_reads():
    called = []
    chat = FakeChat([resp(calls=[call(1)], prompt_tokens=6500), resp('{"findings": []}')])
    r = run_tool_loop(chat, "p", lambda **kw: called.append(kw) or "x")
    assert called == [] and r.refused == 1 and r.stopped == "answered"


def test_sensitive_path_is_refused_not_crashing():
    chat = FakeChat([resp(calls=[call(1, path=".env")]), resp('{"findings": []}')])
    r = run_tool_loop(chat, "p", reader())
    assert r.refused == 1 and r.reads == 0 and r.stopped == "answered"


def test_bad_arguments_do_not_crash():
    bad = NS(id="c1", function=NS(name="read_file", arguments="not json"))
    chat = FakeChat([resp(calls=[bad]), resp('{"findings": []}')])
    assert run_tool_loop(chat, "p", reader()).stopped == "answered"


def test_endless_tool_calls_stop_at_max_turns():
    chat = FakeChat([resp(calls=[call(1)])])
    r = run_tool_loop(chat, "p", reader(), token_limit=10**9, max_turns=3)
    assert r.stopped == "max_turns" and r.final_text is None and chat.n == 3


def test_read_file_returns_numbered_capped_lines():
    out = make_read_file(lambda p: "\n".join(f"l{i}" for i in range(1, 400)), ToolBudget(),
                         max_lines=150)("src/a.py", 10, 1000)
    lines = out.splitlines()
    assert lines[0] == "10 l10" and len(lines) == 150


def test_read_file_budget_and_paths():
    rf = make_read_file(lambda p: "x", ToolBudget(max_calls=1))
    rf("src/a.py")
    with pytest.raises(GuardViolation):
        rf("src/a.py")
    with pytest.raises(GuardViolation):
        make_read_file(lambda p: "x", ToolBudget())("../secret")


@pytest.mark.parametrize("text,expected", [
    ('{"findings": [{"a": 1}]}', [{"a": 1}]),
    ('```json\n{"findings": []}\n```', []),
    ('Here you go: {"findings": []}', []),
    ('[{"a": 1}]', [{"a": 1}]),
    ("no json at all", None),
    ("", None),
    ('{"other": 1}', None),
])
def test_parse_findings(text, expected):
    assert parse_findings(text) == expected


def test_file_content_comes_from_the_embedded_resource():
    from mcp.types import CallToolResult, EmbeddedResource, TextContent, TextResourceContents
    from reviewer.mcp_session import _resource_text, _text

    result = CallToolResult(content=[
        TextContent(type="text", text="successfully downloaded text file (SHA: abc)"),
        EmbeddedResource(type="resource",
                         resource=TextResourceContents(uri="repo://x", text="l1\nl2\n", mime_type="text/plain")),
    ], is_error=False)
    assert _resource_text(result) == "l1\nl2\n"          # no notice line, so line numbers stay right
    assert "successfully downloaded" in _text(result)      # plain calls are unchanged


def test_resources_only_falls_back_to_text_when_there_is_no_resource():
    from mcp.types import CallToolResult, TextContent
    from reviewer.mcp_session import _resource_text

    assert _resource_text(CallToolResult(content=[TextContent(type="text", text="x")], is_error=False)) is None
