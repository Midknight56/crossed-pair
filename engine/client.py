"""Model clients and the cost meter.

NebiusClient calls Nebius Token Factory directly (OpenAI-compatible chat completions), with no router between.
FakeClient returns scripted replies for tests. Both send every call through the CostMeter.
The Ledger keeps every priced call on disk and stops a run before it passes the test share of the one free pool.
"""
import json
import time
from pathlib import Path

BASE_URL = "https://api.tokenfactory.nebius.com/v1"
DEAD_BASE = "http://127.0.0.1:9"  # CROSSED_PAIR_NO_AI=1 (tests/conftest.py): every client points here, with no key
NO_AI_ENV = "CROSSED_PAIR_NO_AI"

# Dollars per 1 million tokens. Source: Nebius model page for Nemotron 3.5 Super VL, read 19 Dec 2026
#. A model not in this table is run unpriced and flagged.
PRICES = {
    "nvidia/Nemotron-3.5-Super-VL": {"in": 0.30, "cached": 0.06, "out": 0.90,
                                      "source": "https://nebius.com/models/nvidia/Nemotron-3.5-Super-VL, read 2026-12-20"},
    # The small model that may sort pages, and the embedding model. Dollars per 1M tokens.
    "nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B": {"in": 0.06, "cached": 0.012, "out": 0.24,
                                              "source": "https://nebius.com/models/nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B, read 2026-12-20"},
    "Qwen/Qwen3-Embedding-8B": {"in": 0.01, "cached": 0.01, "out": 0.0,
                                "source": "https://nebius.com/models/Qwen/Qwen3-Embedding-8B, read 2026-12-20 (input price only; it gives no output)"},
}


class BudgetStop(Exception):
    pass


class CostMeter:
    def __init__(self, prices=None):
        self.prices = PRICES if prices is None else prices
        self.rows = []

    def record(self, model, usage, seconds):
        usage = usage or {}
        tin = int(usage.get("prompt_tokens") or 0)
        tout = int(usage.get("completion_tokens") or 0)
        cached = int(((usage.get("prompt_tokens_details") or {}).get("cached_tokens")) or 0)
        price = self.prices.get(model)
        dollars = None
        if price:
            dollars = ((tin - cached) * price["in"] + cached * price["cached"] + tout * price["out"]) / 1_000_000
        row = {"model": model, "tokens_in": tin, "tokens_cached": cached, "tokens_out": tout,
               "seconds": round(seconds, 3), "dollars": dollars, "priced": price is not None}
        self.rows.append(row)
        return row

    def total(self):
        return {"calls": len(self.rows),
                "dollars": sum(r["dollars"] or 0 for r in self.rows),
                "tokens_in": sum(r["tokens_in"] for r in self.rows),
                "tokens_out": sum(r["tokens_out"] for r in self.rows),
                "seconds": sum(r["seconds"] for r in self.rows),
                "unpriced_calls": sum(not r["priced"] for r in self.rows)}


class RequestTooLarge(RuntimeError):
    """HTTP 413: the server refused the request for its size."""


class FakeClient:
    """Returns the scripted replies in order. Records (model, messages) of each call."""

    def __init__(self, replies, meter=None):
        self.replies = list(replies)
        self.meter = meter or CostMeter({})
        self.calls = []
        self.kws = []

    def chat(self, model, messages, **kw):
        self.calls.append((model, messages))
        self.kws.append(kw)
        text = self.replies.pop(0)
        if isinstance(text, Exception):
            raise text
        cut = False
        if isinstance(text, dict):  # {"text": ..., "cut": True}: a reply stopped at the output cap
            text, cut = text["text"], bool(text.get("cut"))
        usage = {"prompt_tokens": 1000, "completion_tokens": max(1, len(text) // 4)}
        return {"text": text, "cost": self.meter.record(model, usage, 0.0), "raw": None, "cut": cut}


class NebiusClient:
    """An OpenAI compatible chat client. Nebius Token Factory by default. The same class serves another
    provider through base_url and model_alias (the provider's id for our model id); the meter still prices
    each call under our model id, which gives what the call would cost on Nebius."""

    RETRY_CODES = (429, 500, 502, 503, 504, 529)

    def __init__(self, api_key, meter=None, ledger=None, timeout=300.0, base_url=BASE_URL, model_alias=None,
                 min_interval=0.0, retry_waits=(5, 15, 45), transport=None, label="Token Factory", json_mode=True):
        import httpx  # only needed for live calls
        import os
        if os.environ.get(NO_AI_ENV) == "1" and transport is None:  # a test run: never the real AI
            base_url, api_key = DEAD_BASE + "/v1", "no-key-in-tests"
        kw = {"transport": transport} if transport is not None else {}
        self.http = httpx.Client(base_url=base_url, timeout=timeout,
                                 headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}, **kw)
        self.meter = meter or CostMeter()
        self.ledger = ledger
        self.alias = model_alias or {}
        self.min_interval = min_interval  # seconds between calls, to stay under a rate limit
        self.retry_waits = retry_waits
        self.label = label
        self.json_mode = json_mode
        self._last = 0.0
        self.calls = []
        self.extra = {}  # more fields for every request, such as {"chat_template_kwargs": {"enable_thinking": False}}

    def models(self):
        r = self.http.get("/models")
        r.raise_for_status()
        return [m.get("id") for m in r.json().get("data", [])]

    def _post(self, body):
        waits = list(self.retry_waits)
        while True:
            gap = self.min_interval - (time.time() - self._last)
            if gap > 0:
                time.sleep(gap)
            self._last = time.time()
            r = self.http.post("/chat/completions", content=json.dumps(body))
            if r.status_code in self.RETRY_CODES and waits:
                time.sleep(waits.pop(0))
                continue
            return r

    # The vision model thinks before it answers, and the thinking counts as output. 4096 was too few on the
    # first live case (25 Dec 2026: finish "length", empty answer). 16384 out costs at most $0.015 a call.
    MAX_TOKENS = 16384

    def chat(self, model, messages, max_tokens=MAX_TOKENS, temperature=0.0, json_mode=None, estimate=0.05, extra=None):
        if self.ledger is not None:
            self.ledger.check(estimate)
        body = {"model": self.alias.get(model, model), "messages": messages, "max_tokens": max_tokens, "temperature": temperature}
        if self.json_mode if json_mode is None else json_mode:
            body["response_format"] = {"type": "json_object"}
        body.update(self.extra)
        body.update(extra or {})
        t0 = time.time()
        r = self._post(body)
        seconds = time.time() - t0
        if r.status_code == 413:
            raise RequestTooLarge(f"{self.label} HTTP 413: {r.text[:200]}")
        if r.status_code >= 400:
            raise RuntimeError(f"{self.label} HTTP {r.status_code}: {r.text[:400]}")
        data = r.json()
        cost = self.meter.record(model, data.get("usage"), seconds)
        if self.ledger is not None:
            self.ledger.add(cost)
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        self.calls.append((model, len(messages)))
        return {"text": msg.get("content") or "", "cost": cost, "cut": choice.get("finish_reason") == "length",
                "raw": {"id": data.get("id"), "usage": data.get("usage"), "finish": choice.get("finish_reason")}}


class Ledger:
    """Every priced call of our tests, kept on disk across runs. Stops a run before it passes the
    test share of the one free pool (engine.serve.TEST_BUDGET_DOLLARS)."""

    def __init__(self, path, free_dollars, cap_dollars):
        self.path = Path(path)
        self.free = float(free_dollars)
        self.cap = float(cap_dollars)
        self._used = 0.0
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    self._used += json.loads(line).get("dollars") or 0.0

    def used(self):
        return self._used

    def add(self, row):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps({**row, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
        self._used += row.get("dollars") or 0.0

    def check(self, estimate):
        if self._used + estimate > self.cap:
            raise BudgetStop(f"stop: used ${self._used:.4f} + next call about ${estimate:.4f} passes our test share ${self.cap:.2f}")

    def line(self):
        return (f"used ${self._used:.4f} / free ${self.free:.2f} "
                f"(our tests may use: ${self.cap:.2f}, left for us: ${self.cap - self._used:.4f})")
