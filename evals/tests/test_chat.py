import json
from reviewer.llm_tools import run_tool_loop
from evals.gemini_client import Client

TOOL_TURN = {"choices": [{"message": {"content": None, "tool_calls": [
    {"id": "c1", "type": "function",
     "function": {"name": "read_file", "arguments": json.dumps({"path": "a.py"})}}]}}],
    "usage": {"prompt_tokens": 100, "completion_tokens": 10}}
FINAL_TURN = {"choices": [{"message": {"content": json.dumps({"findings": []})}}],
              "usage": {"prompt_tokens": 150, "completion_tokens": 5}}


def make(tmp_path, responses):
    it, sent = iter(responses), []

    def transport(payload):
        sent.append(payload)
        return 200, next(it)
    return Client("m", tmp_path, transport=transport, sleep=lambda s: None), sent


def loop(client, run=1):
    return run_tool_loop(lambda m, t: client.chat(m, t, run), "review this", lambda path, **kw: "code")


def test_tool_loop_runs_through_the_gemini_client(tmp_path):
    client, sent = make(tmp_path, [TOOL_TURN, FINAL_TURN])
    res = loop(client)
    assert (res.stopped, res.reads) == ("answered", 1)
    assert (res.prompt_tokens, res.completion_tokens) == (250, 15)
    assert len(sent) == 2 and client.stats["requests"] == 2
    assert sent[1]["messages"][-1] == {"role": "tool", "tool_call_id": "c1", "content": "code"}


def test_second_pass_is_served_from_the_cache(tmp_path):
    client, _ = make(tmp_path, [TOOL_TURN, FINAL_TURN])
    loop(client)
    again, sent = make(tmp_path, [])
    res = loop(again)
    assert res.reads == 1 and sent == [] and again.stats["cached"] == 2


def test_runs_are_independent(tmp_path):
    client, sent = make(tmp_path, [TOOL_TURN, FINAL_TURN, TOOL_TURN, FINAL_TURN])
    loop(client, run=1)
    loop(client, run=2)
    assert len(sent) == 4