"""The free credit can end before judging ends.

Builder terms C.2: credits "expire 90 days from the date of issuance". Worst case the last day is 24 Mar 2027,
UTC-5 time. After it, any use is billed to a card. So after that day both doors serve saved real
runs and say so, and no paid call goes out. The date moves only by a decision, never by code.
"""
import datetime as dt

from engine import serve
from engine.serve import Server

PAIR = {"id": "P01"}
SAVED = {"P01": {"verdict": "on_list", "run": "live-20270101-120000"}}
CODE = "judge-code-for-tests-only-7f3a"

# 25 Mar 2027 00:00 UTC-5 = 05:00 UTC
FIRST_DAY_AFTER = dt.datetime(2027, 3, 25, 5, 0, tzinfo=dt.timezone.utc).timestamp()


def make(tmp_path, t, calls):
    def live(pair):
        calls.append(pair["id"])
        return {"verdict": "on_list"}, 0.01
    return Server(tmp_path / "spend.jsonl", saved_runs=SAVED, live_fn=live, clock=lambda: t, judge_code=CODE)


def test_the_credit_last_day_is_24_march_2027_in_utc5():
    assert serve.CREDIT_LAST_DAY == dt.date(2027, 3, 24)


def test_a_judge_gets_a_saved_run_after_the_credit_last_day_and_no_paid_call(tmp_path):
    calls = []
    out = make(tmp_path, FIRST_DAY_AFTER, calls).answer("judge-1", PAIR, code=CODE)
    assert out["door"] == "judge"
    assert out["mode"] == "saved" and out["why"] == "credit_end"
    assert calls == []


def test_the_public_door_gets_a_saved_run_after_the_credit_last_day_and_no_paid_call(tmp_path):
    calls = []
    out = make(tmp_path, FIRST_DAY_AFTER + 86_400 * 10, calls).answer("visitor-1", PAIR)
    assert out["door"] == "public"
    assert out["mode"] == "saved" and out["why"] == "credit_end"
    assert calls == []


def test_the_last_minute_of_the_credit_last_day_is_still_live_for_both_doors(tmp_path):
    calls = []
    s = make(tmp_path, FIRST_DAY_AFTER - 60, calls)
    assert s.answer("judge-1", PAIR, code=CODE)["mode"] == "live"
    assert s.answer("visitor-1", PAIR)["mode"] == "live"
    assert len(calls) == 2


def test_after_the_credit_last_day_with_no_saved_run_the_reply_is_paused_and_says_why(tmp_path):
    calls = []
    out = make(tmp_path, FIRST_DAY_AFTER, calls).answer("judge-1", {"id": "P99"}, code=CODE)
    assert out["mode"] == "paused" and out["why"] == "credit_end"
    assert calls == []


def test_the_money_report_says_when_the_credit_ends():
    m = {"judge_left": 4.0, "judge_used": 0.0, "public_used": 0.0, "public_left": 2.25, "public_today": 0.0,
         "total": 0.0, "hard_stop": 12.0}
    assert "credit last day 2027-03-24 (UTC-5)" in serve.money_report(m)
