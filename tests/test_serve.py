"""The server side any version of the app needs: a spend ledger, a daily cap, saved real runs at the cap,
many visitors at once, and a rate limit per visitor. No page, no network: live calls are a fake function."""
import threading
import time

import pytest

from engine import serve
from engine.serve import Server

PAIR = {"id": "P01"}
SAVED = {"P01": {"verdict": "on_list", "run": "live-20270101-120000", "date": "2027-01-01"}}


class Clock:
    def __init__(self, t=1_800_000_000.0):  # a fixed UTC time
        self.t = t

    def __call__(self):
        return self.t


def live_ok(cost=0.01, sleep=0.0, calls=None):
    def fn(pair):
        if calls is not None:
            calls.append(pair["id"])
        if sleep:
            time.sleep(sleep)
        return {"verdict": "on_list"}, cost
    return fn


def make(tmp_path, live, clock=None, saved=SAVED, **kw):
    kw.setdefault("public_first_day", None)  # these tests check money, not the public days
    kw.setdefault("public_last_day", None)
    return Server(tmp_path / "spend.jsonl", saved_runs=saved, live_fn=live, clock=clock or Clock(), judge_code=None, **kw)


# the constants

def test_our_share_of_the_one_pool_follows_the_hub_budget():
    # one $25 pool; the tests get a quarter
    # and a quarter for its live app, and a $12.00 hard stop.
    assert serve.FREE_CREDIT_DOLLARS == 25.00
    assert serve.TEST_BUDGET_DOLLARS == 6.25
    assert serve.PUBLIC_BUDGET_DOLLARS == 6.25
    assert serve.HARD_STOP_DOLLARS == 12.00
    assert serve.TEST_BUDGET_DOLLARS + serve.PUBLIC_BUDGET_DOLLARS <= serve.FREE_CREDIT_DOLLARS / 2


def test_the_public_daily_cap_times_the_live_days_stays_inside_the_app_budget():
    assert serve.LIVE_DAYS == 14  # 11 Mar 2027 to 24 Mar 2027, both days counted
    assert serve.PUBLIC_DAILY_CAP_DOLLARS * serve.LIVE_DAYS <= serve.PUBLIC_BUDGET_DOLLARS


# the cap

def test_under_the_cap_the_answer_is_live_and_the_ledger_holds_the_real_cost(tmp_path):
    s = make(tmp_path, live_ok(cost=0.013))
    out = s.answer("visitor-a", PAIR)
    assert out["mode"] == "live"
    assert s.ledger.spent_today(s.clock()) == pytest.approx(0.013)


def test_at_the_daily_cap_a_saved_real_run_is_served_and_nothing_is_called(tmp_path):
    calls = []
    s = make(tmp_path, live_ok(calls=calls), public_daily_cap=0.05, estimate=0.05)
    s.ledger.add(0.05, s.clock(), "earlier", door="public")
    out = s.answer("visitor-a", PAIR)
    assert out["mode"] == "saved"
    assert out["answer"]["run"] == "live-20270101-120000"
    assert calls == []


def test_at_the_cap_with_no_saved_run_the_answer_is_paused(tmp_path):
    calls = []
    s = make(tmp_path, live_ok(calls=calls), public_daily_cap=0.05, estimate=0.05, saved={})
    s.ledger.add(0.05, s.clock(), "earlier", door="public")
    out = s.answer("visitor-a", PAIR)
    assert out["mode"] == "paused"
    assert calls == []


def test_the_daily_cap_starts_again_the_next_utc_minus_5_day(tmp_path):
    clock = Clock()
    s = make(tmp_path, live_ok(), clock=clock, public_daily_cap=0.05, estimate=0.05)
    s.ledger.add(0.05, clock(), "earlier", door="public")
    assert s.answer("v", PAIR)["mode"] == "saved"
    clock.t += 86_400
    assert s.answer("v", PAIR)["mode"] == "live"


def test_the_hard_stop_holds_even_on_a_fresh_day(tmp_path):
    clock = Clock()
    s = make(tmp_path, live_ok(), clock=clock, hard_stop=1.0, estimate=0.05)
    s.ledger.add(0.99, clock() - 10 * 86_400, "tests long ago")
    assert s.answer("v", PAIR)["mode"] == "saved"


# many visitors at once

def test_many_visitors_at_once_never_pass_the_cap(tmp_path):
    s = make(tmp_path, live_ok(cost=0.05, sleep=0.05), public_daily_cap=0.20, estimate=0.05, per_visitor_per_hour=100,
             max_live_at_once=50)
    outs = []
    threads = [threading.Thread(target=lambda i=i: outs.append(s.answer(f"v{i}", PAIR))) for i in range(20)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sum(o["mode"] == "live" for o in outs) == 4
    assert s.ledger.spent_today(s.clock()) <= 0.20 + 1e-9


def test_no_more_than_the_set_number_of_live_calls_run_at_once(tmp_path):
    running, peak, lock = [0], [0], threading.Lock()

    def fn(pair):
        with lock:
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        time.sleep(0.05)
        with lock:
            running[0] -= 1
        return {"verdict": "on_list"}, 0.001

    s = make(tmp_path, fn, max_live_at_once=3, per_visitor_per_hour=100)
    threads = [threading.Thread(target=lambda i=i: s.answer(f"v{i}", PAIR)) for i in range(12)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert peak[0] <= 3


# one visitor

def test_a_visitor_over_the_hourly_limit_gets_saved_runs_and_others_stay_live(tmp_path):
    clock = Clock()
    s = make(tmp_path, live_ok(), clock=clock, per_visitor_per_hour=5, public_daily_cap=1.00)
    modes = [s.answer("same", PAIR)["mode"] for _ in range(6)]
    assert modes == ["live"] * 5 + ["saved"]
    assert s.answer("other", PAIR)["mode"] == "live"
    clock.t += 3_601
    assert s.answer("same", PAIR)["mode"] == "live"


def test_a_failed_live_call_frees_its_reservation_and_does_not_crash(tmp_path):
    def boom(pair):
        raise RuntimeError("HTTP 529")
    s = make(tmp_path, boom)
    out = s.answer("v", PAIR)
    assert out["mode"] == "saved"
    assert s.ledger.spent_today(s.clock()) == 0
    assert sum(s.ledger.reserved.values()) == 0


# the ledger

def test_the_ledger_survives_a_restart(tmp_path):
    clock = Clock()
    s = make(tmp_path, live_ok(cost=0.02), clock=clock)
    s.answer("v", PAIR)
    s2 = make(tmp_path, live_ok(), clock=clock)
    assert s2.ledger.spent_today(clock()) == pytest.approx(0.02)
    assert s2.ledger.spent_total() == pytest.approx(0.02)


def test_the_ledger_never_stores_a_visitor_id_as_given(tmp_path):
    s = make(tmp_path, live_ok())
    s.answer("203.0.113.7", PAIR)
    assert "203.0.113.7" not in (tmp_path / "spend.jsonl").read_text(encoding="utf-8")


def test_a_timeout_may_have_been_billed_so_it_counts_the_estimate(tmp_path):
    def slow(pair):
        raise TimeoutError("read timed out")
    s = make(tmp_path, slow, estimate=0.05)
    out = s.answer("v", PAIR)
    assert out["mode"] == "saved"
    assert s.ledger.spent_today(s.clock()) == pytest.approx(0.05)
    assert sum(s.ledger.reserved.values()) == 0
