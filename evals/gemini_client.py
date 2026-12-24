"""Minimal OpenAI-compatible client (Gemini by default): disk cache, retries, daily request counter per model."""
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
import http.client

BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
RETRY_STATUS = {429, 500, 502, 503, 504, 599}
BACKOFF = [5, 10, 20, 40, 80]  # seconds


class DailyLimitReached(Exception):
    pass


class ApiError(Exception):
    pass


def quota_day(now=None):
    """Gemini daily quotas reset at midnight Pacific time (UTC-8 in winter)."""
    now = now or datetime.now(timezone.utc)
    return (now - timedelta(hours=8)).date().isoformat()


class Client:
    def __init__(self, model, cache_dir, daily_limit=450, pause=4.5, temperature=0.0,
                 api_key=None, transport=None, sleep=time.sleep, base_url=BASE):
        self.model, self.cache_dir, self.base_url = model, Path(cache_dir), base_url
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.daily_limit, self.pause, self.temperature = daily_limit, pause, temperature
        self.key = api_key or os.getenv("GEMINI_API_KEY")
        self.transport, self.sleep = transport or self._http, sleep
        if transport is None and not self.key:
            raise ValueError("API key is missing (is .env loaded?)")
        self.stats = {"cached": 0, "requests": 0}

    def _counter(self):
        slug = re.sub(r"[^A-Za-z0-9]+", "_", self.model).strip("_")
        return self.cache_dir / f"_requests_{quota_day()}_{slug}.json"

    def requests_today(self):
        p = self._counter()
        return json.loads(p.read_text(encoding="utf-8"))["n"] if p.exists() else 0

    def _http(self, payload):
        req = urllib.request.Request(
            self.base_url + "/chat/completions", data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")[:300]
        except (OSError, http.client.HTTPException) as e:
            return 599, f"{type(e).__name__}: {e}"[:300]

    def complete(self, prompt, run=1):
        """Returns {"text", "usage"}. The run number is part of the cache key, so runs are independent."""
        payload = {"model": self.model, "temperature": self.temperature,
                   "messages": [{"role": "user", "content": prompt}],
                   "response_format": {"type": "json_object"}}
        key = hashlib.sha256(json.dumps([payload, run], sort_keys=True).encode("utf-8")).hexdigest()
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            self.stats["cached"] += 1
            return json.loads(path.read_text(encoding="utf-8"))
        for attempt in range(len(BACKOFF) + 1):
            if self.requests_today() >= self.daily_limit:
                raise DailyLimitReached(f"{self.daily_limit} requests used today: resume tomorrow")
            self._counter().write_text(json.dumps({"n": self.requests_today() + 1}), encoding="utf-8")
            self.stats["requests"] += 1
            status, data = self.transport(payload)
            if status == 200:
                out = {"text": data["choices"][0]["message"].get("content") or "",
                       "usage": data.get("usage", {})}
                path.write_text(json.dumps(out), encoding="utf-8")
                self.sleep(self.pause)
                return out
            if status == 429 and "perday" in str(data).lower().replace(" ", ""):
                raise DailyLimitReached(f"Provider daily quota reached: {str(data)[:200]}")
            if status in RETRY_STATUS and attempt < len(BACKOFF):
                self.sleep(BACKOFF[attempt])
                continue
            raise ApiError(f"HTTP {status}: {data}")
    def _remember(self, data):
        """Keep Gemini 3's thought_signature of each tool call so it can be sent back."""
        sigs = self.__dict__.setdefault("_signatures", {})
        for choice in data.get("choices", []):
            for tc in (choice.get("message", {}).get("tool_calls") or []):
                if tc.get("extra_content"):
                    sigs[_sig_key(tc)] = tc["extra_content"]
        return data

    def _with_signatures(self, messages):
        sigs = self.__dict__.get("_signatures", {})
        out = []
        for m in messages:
            if m.get("tool_calls"):
                m = {**m, "tool_calls": [
                    {**tc, "extra_content": sigs[_sig_key(tc)]} if _sig_key(tc) in sigs else tc
                    for tc in m["tool_calls"]]}
            out.append(m)
        return out
    def chat(self, messages, tools, run=1):
        """Tool-calling request. Same cache, retries and daily counter as complete(); returns an
        OpenAI-style object (choices[0].message.tool_calls, usage)."""
        payload = {"model": self.model, "temperature": self.temperature,
                   "messages": self._with_signatures(messages), "tools": tools, "tool_choice": "auto"}
        key = hashlib.sha256(json.dumps([payload, run], sort_keys=True).encode("utf-8")).hexdigest()
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            self.stats["cached"] += 1
            return _as_obj(_normalize(self._remember(json.loads(path.read_text(encoding="utf-8")))))
        for attempt in range(len(BACKOFF) + 1):
            if self.requests_today() >= self.daily_limit:
                raise DailyLimitReached(f"{self.daily_limit} requests used today: resume tomorrow")
            self._counter().write_text(json.dumps({"n": self.requests_today() + 1}), encoding="utf-8")
            self.stats["requests"] += 1
            status, data = self.transport(payload)
            if status == 200:
                path.write_text(json.dumps(data), encoding="utf-8")
                self.sleep(self.pause)
                return _as_obj(_normalize(self._remember(data)))
            if status == 429 and "perday" in str(data).lower().replace(" ", ""):
                raise DailyLimitReached(f"Provider daily quota reached: {str(data)[:200]}")
            if status in RETRY_STATUS and attempt < len(BACKOFF):
                self.sleep(BACKOFF[attempt])
                continue
            raise ApiError(f"HTTP {status}: {data}")

def _normalize(data):
    """Gemini omits 'content' on tool-call messages; the bot's loop reads msg.content."""
    for choice in data.get("choices", []):
        msg = choice.get("message", {})
        msg.setdefault("content", None)
        msg.setdefault("tool_calls", None)
    return data

def _as_obj(x):
    """dict -> attribute access, so the bot's tool loop (OpenAI-style objects) can use cached JSON."""
    if isinstance(x, dict):
        return SimpleNamespace(**{k: _as_obj(v) for k, v in x.items()})
    if isinstance(x, list):
        return [_as_obj(v) for v in x]
    return x

def _sig_key(tc):
    return tc.get("id") or json.dumps([tc["function"]["name"], tc["function"]["arguments"]])