import json
import sys
import types

from evals.gemini_client import Client
from evals.run import review_pr

DIFF = """diff --git a/a.py b/a.py
--- a/a.py
+++ b/a.py
@@ -1,2 +1,3 @@
 x = 1
+y = foo(x)
 z = 2
"""
FINDING = {"file": "a.py", "line": 2, "severity": "medium",
           "message": "foo(x) may return None so y breaks later", "confidence": 0.9}
PR = {"id": "t-1", "repo": "acme/app", "comments": ["known"]}


def reply(content=None, tool_calls=None, p=100, c=10):
    msg = {"content": content}
    if tool_calls:
        msg["tool_calls"] = tool_calls
    return {"choices": [{"message": msg}], "usage": {"prompt_tokens": p, "completion_tokens": c}}


READ = reply(tool_calls=[{"id": "c1", "type": "function",
                          "function": {"name": "read_file", "arguments": json.dumps({"path": "a.py"})}}])
GOOD = reply(json.dumps({"findings": [FINDING]}), p=150, c=20)


class Files:
    def fetch(self, path):
        return "x = 1\ny = foo(x)\nz = 2"


def setup(monkeypatch, tmp_path, responses):
    fake = types.SimpleNamespace(GENERIC_TEMPLATE="{diff}", PLAYBOOK_TEMPLATE="{agents_md}\n{diff}",
                                 _clean=lambda x: x)
    monkeypatch.setitem(sys.modules, "reviewer.llm", fake)
    import reviewer
    monkeypatch.setattr(reviewer, "llm", fake, raising=False)
    it, sent = iter(responses), []

    def transport(payload):
        sent.append(payload)
        return 200, next(it)
    return Client("m", tmp_path, transport=transport, sleep=lambda s: None), sent


def test_tools_path_reads_a_file_then_answers(monkeypatch, tmp_path):
    client, sent = setup(monkeypatch, tmp_path, [READ, GOOD])
    res = review_pr(PR, DIFF, "RULES", False, client, 1, tools=True, files=Files())
    assert len(res["posted"]) == 1 and res["tool_reads"] == 1 and res["plain_chunks"] == 0
    assert (res["tokens_in"], res["tokens_out"], res["model_calls"]) == (250, 30, 2)
    assert all("tools" in p for p in sent)


def test_unusable_tool_answer_falls_back_to_one_plain_call(monkeypatch, tmp_path):
    client, sent = setup(monkeypatch, tmp_path, [reply("not json at all"), GOOD])
    res = review_pr(PR, DIFF, "RULES", False, client, 1, tools=True, files=Files())
    assert len(res["posted"]) == 1 and res["plain_chunks"] == 1
    assert "tools" in sent[0] and "tools" not in sent[1]


def test_without_tools_the_request_has_no_tools(monkeypatch, tmp_path):
    client, sent = setup(monkeypatch, tmp_path, [GOOD])
    res = review_pr(PR, DIFF, None, False, client, 1)
    assert len(res["posted"]) == 1 and "tools" not in sent[0] and res["tool_reads"] == 0