import pytest

from evals.gemini_client import ApiError, Client, DailyLimitReached
from evals.run import resolve_ids

OK = (200, {"choices": [{"message": {"content": '{"findings": []}'}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 2}})


def make(tmp_path, responses, **kw):
    calls, sleeps = [], []

    def transport(payload):
        calls.append(payload)
        return responses.pop(0) if len(responses) > 1 else responses[0]

    return Client("m", tmp_path, transport=transport, sleep=sleeps.append, api_key="x", **kw), calls, sleeps


def test_cache_prevents_a_second_request_and_runs_are_independent(tmp_path):
    client, calls, _ = make(tmp_path, [OK])
    client.complete("p", run=1)
    client.complete("p", run=1)
    assert len(calls) == 1 and client.stats["cached"] == 1
    client.complete("p", run=2)
    assert len(calls) == 2


def test_503_is_retried_after_backoff(tmp_path):
    client, calls, sleeps = make(tmp_path, [(503, "busy"), OK])
    assert client.complete("p")["usage"]["prompt_tokens"] == 10
    assert len(calls) == 2 and sleeps[0] == 5


def test_daily_limit_stops_the_run(tmp_path):
    client, calls, _ = make(tmp_path, [OK], daily_limit=2)
    client.complete("a")
    client.complete("b")
    with pytest.raises(DailyLimitReached):
        client.complete("c")
    assert len(calls) == 2


def test_client_errors_are_not_retried(tmp_path):
    client, calls, _ = make(tmp_path, [(400, "bad request")])
    with pytest.raises(ApiError):
        client.complete("p")
    assert len(calls) == 1


def test_held_out_set_is_refused_without_final():
    split = {"heldout": ["a"], "ablation": ["b", "c"]}
    with pytest.raises(SystemExit):
        resolve_ids(split, "heldout")
    assert resolve_ids(split, "heldout", final=True) == ["a"]
    assert resolve_ids(split, "ablation", limit=1) == ["b"]