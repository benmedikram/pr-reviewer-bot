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

def test_tool_call_reply_without_a_content_key_is_accepted(tmp_path):
    no_content = {"choices": [{"message": {
        "tool_calls": TOOL_TURN["choices"][0]["message"]["tool_calls"]}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 10}}
    client, _ = make(tmp_path, [no_content, FINAL_TURN])
    res = loop(client)
    assert (res.stopped, res.reads) == ("answered", 1)


def test_dropped_connection_is_a_retryable_599(tmp_path, monkeypatch):
    import http.client
    import urllib.request

    def boom(*a, **k):
        raise http.client.RemoteDisconnected("closed")
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    status, text = Client("m", tmp_path, api_key="k", sleep=lambda s: None)._http({"x": 1})
    assert status == 599 and "RemoteDisconnected" in text

def test_thought_signature_is_echoed_back_and_replays_from_cache(tmp_path):
    turn = json.loads(json.dumps(TOOL_TURN))
    turn["choices"][0]["message"]["tool_calls"][0]["extra_content"] = {
        "google": {"thought_signature": "SIG"}}
    client, sent = make(tmp_path, [turn, FINAL_TURN])
    loop(client)
    assert sent[1]["messages"][1]["tool_calls"][0]["extra_content"] == {
        "google": {"thought_signature": "SIG"}}
    again, sent2 = make(tmp_path, [])
    assert loop(again).reads == 1 and sent2 == []