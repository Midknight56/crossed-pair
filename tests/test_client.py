import json

import pytest

from engine.client import BudgetStop, CostMeter, FakeClient, Ledger

PRICES = {"nvidia/Nemotron-3.5-Super-VL": {"in": 0.30, "cached": 0.06, "out": 0.90, "source": "test"}}


def test_meter_prices_a_call():
    m = CostMeter(PRICES)
    row = m.record("nvidia/Nemotron-3.5-Super-VL", {"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000}, seconds=2.0)
    assert row["dollars"] == pytest.approx(1.20)
    assert row["priced"] is True


def test_meter_prices_cached_tokens_at_the_cached_rate():
    m = CostMeter(PRICES)
    usage = {"prompt_tokens": 1_000_000, "completion_tokens": 0, "prompt_tokens_details": {"cached_tokens": 500_000}}
    row = m.record("nvidia/Nemotron-3.5-Super-VL", usage, seconds=1.0)
    assert row["dollars"] == pytest.approx(0.5 * 0.30 + 0.5 * 0.06)


def test_meter_flags_an_unknown_price():
    m = CostMeter(PRICES)
    row = m.record("someone/else", {"prompt_tokens": 10, "completion_tokens": 10}, seconds=0.1)
    assert row["priced"] is False
    assert row["dollars"] is None
    assert m.total()["unpriced_calls"] == 1


def test_fake_client_returns_scripted_replies_and_meters_them():
    m = CostMeter(PRICES)
    c = FakeClient(['{"verdict": "not_on_list", "evidence": []}'], meter=m)
    out = c.chat("nvidia/Nemotron-3.5-Super-VL", [{"role": "user", "content": "x"}])
    assert json.loads(out["text"])["verdict"] == "not_on_list"
    assert out["cost"]["model"] == "nvidia/Nemotron-3.5-Super-VL"
    assert len(c.calls) == 1
    assert m.total()["calls"] == 1


def test_fake_client_runs_out():
    c = FakeClient([])
    with pytest.raises(IndexError):
        c.chat("m", [])


def test_ledger_reports_used_and_free(tmp_path):
    led = Ledger(tmp_path / "ledger.jsonl", free_dollars=25.0, cap_dollars=6.25)
    led.add({"model": "m", "dollars": 0.75})
    led.add({"model": "m", "dollars": 0.25})
    assert led.used() == pytest.approx(1.0)
    assert led.line() == "used $1.0000 / free $25.00 (our tests may use: $6.25, left for us: $5.2500)"


def test_ledger_stops_at_our_test_share(tmp_path):
    led = Ledger(tmp_path / "ledger.jsonl", free_dollars=25.0, cap_dollars=6.25)
    led.add({"model": "m", "dollars": 6.15})
    led.check(0.05)
    with pytest.raises(BudgetStop):
        led.check(0.20)


def test_ledger_survives_a_restart(tmp_path):
    p = tmp_path / "ledger.jsonl"
    Ledger(p, free_dollars=25.0, cap_dollars=6.25).add({"model": "m", "dollars": 2.0})
    assert Ledger(p, free_dollars=25.0, cap_dollars=6.25).used() == pytest.approx(2.0)


def test_every_model_we_plan_to_call_has_a_price_with_its_source():
    from engine.client import PRICES, CostMeter
    for m in ("nvidia/Nemotron-3.5-Super-VL", "nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B", "Qwen/Qwen3-Embedding-8B"):
        assert m in PRICES and PRICES[m]["source"].startswith("https://nebius.com/models/")
        assert CostMeter(PRICES).record(m, {"prompt_tokens": 1_000_000, "completion_tokens": 0}, 0)["dollars"] == PRICES[m]["in"]


def _mock_client(handler, **kw):
    import httpx
    from engine.client import NebiusClient
    return NebiusClient("k", transport=httpx.MockTransport(handler), **kw)


def test_a_provider_alias_sends_the_provider_model_id_and_meters_under_ours():
    import httpx
    seen = []

    def handler(req):
        seen.append(json.loads(req.content)["model"])
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}],
                                         "usage": {"prompt_tokens": 1000, "completion_tokens": 10}})
    from engine.client import PRICES, CostMeter
    c = _mock_client(handler, meter=CostMeter(PRICES), model_alias={"nvidia/Nemotron-3.5-Super-VL": "nvidia/other-id"})
    out = c.chat("nvidia/Nemotron-3.5-Super-VL", [])
    assert seen == ["nvidia/other-id"]
    assert out["cost"]["model"] == "nvidia/Nemotron-3.5-Super-VL"
    assert out["cost"]["dollars"] == pytest.approx((1000 * 0.30 + 10 * 0.90) / 1e6)


def test_a_429_is_retried_and_then_answers():
    import httpx
    n = [0]

    def handler(req):
        n[0] += 1
        if n[0] < 3:
            return httpx.Response(429, text="slow down")
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}], "usage": {}})
    c = _mock_client(handler, retry_waits=(0, 0, 0))
    assert c.chat("m", [])["text"] == "ok"
    assert n[0] == 3



def test_the_output_cap_leaves_room_for_the_model_to_think_and_a_cut_reply_is_flagged():
    # 25 Dec 2026, first live case: call 2 used all 4096 output tokens thinking and returned empty text
    import httpx
    seen = []

    def handler(req):
        seen.append(json.loads(req.content)["max_tokens"])
        return httpx.Response(200, json={"choices": [{"message": {"content": ""}, "finish_reason": "length"}],
                                         "usage": {"prompt_tokens": 10, "completion_tokens": 16384}})
    out = _mock_client(handler).chat("nvidia/Nemotron-3.5-Super-VL", [])
    assert seen == [16384]
    assert out["cut"] is True
