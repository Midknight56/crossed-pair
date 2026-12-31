"""The public door only opens at the end.

The public door gives live answers only from 11 Mar to 24 Mar 2027, UTC-5 days: 14 days at $0.16 a day,
14 x 0.16 = 2.24, inside the public share of 2.25. Before and after, it shows saved real runs and says so.
The judge door is live at any time up to the credit's last day.
"""
import datetime as dt

import pytest

from engine import serve
from engine.serve import Server

PAIR = {"id": "P01"}
SAVED = {"P01": {"verdict": "on_list", "run": "live-20261225-090857"}}
CODE = "judge-code-for-tests-only-7f3a"


def utc5(y, m, d, hh=0, mm=0):
    return dt.datetime(y, m, d, hh, mm, tzinfo=serve.DAY_ZONE).timestamp()


def make(tmp_path, t, calls, **kw):
    def live(pair):
        calls.append(pair["id"])
        return {"verdict": "on_list"}, 0.01
    return Server(tmp_path / "spend.jsonl", saved_runs=SAVED, live_fn=live, clock=lambda: t, judge_code=CODE, **kw)


def test_the_numbers_of_the_public_days():
    assert serve.PUBLIC_FIRST_DAY == dt.date(2027, 3, 11)
    assert serve.PUBLIC_LAST_DAY == dt.date(2027, 3, 24)
    assert serve.LIVE_DAYS == (serve.PUBLIC_LAST_DAY - serve.PUBLIC_FIRST_DAY).days + 1 == 14
    assert serve.PUBLIC_DAILY_CAP_DOLLARS == 0.16
    assert serve.PUBLIC_DAILY_CAP_DOLLARS * serve.LIVE_DAYS <= serve.PUBLIC_SHARE_DOLLARS
    assert serve.PUBLIC_LAST_DAY <= serve.CREDIT_LAST_DAY


def test_before_the_first_public_day_a_visitor_gets_a_saved_run_and_no_paid_call(tmp_path):
    calls = []
    out = make(tmp_path, utc5(2027, 3, 10, 23, 59), calls).answer("visitor-1", PAIR)
    assert out["door"] == "public" and out["mode"] == "saved" and out["why"] == "public_not_open"
    assert calls == []


def test_before_the_first_public_day_a_judge_is_live(tmp_path):
    calls = []
    out = make(tmp_path, utc5(2027, 1, 15), calls).answer("judge-1", PAIR, code=CODE)
    assert out["door"] == "judge" and out["mode"] == "live"
    assert calls == ["P01"]


def test_the_first_minute_of_the_first_public_day_is_live(tmp_path):
    calls = []
    out = make(tmp_path, utc5(2027, 3, 11, 0, 0), calls).answer("visitor-1", PAIR)
    assert out["mode"] == "live" and calls == ["P01"]


def test_the_last_minute_of_the_last_public_day_is_live(tmp_path):
    calls = []
    out = make(tmp_path, utc5(2027, 3, 24, 23, 59), calls).answer("visitor-1", PAIR)
    assert out["mode"] == "live"


def test_after_the_last_public_day_a_visitor_gets_a_saved_run_even_if_the_credit_lasts(tmp_path):
    calls = []
    s = make(tmp_path, utc5(2027, 3, 25, 0, 0), calls, credit_last_day=dt.date(2027, 4, 9))
    out = s.answer("visitor-1", PAIR)
    assert out["mode"] == "saved" and out["why"] == "public_closed"
    assert s.answer("judge-1", PAIR, code=CODE)["mode"] == "live"  # the judge door follows the credit
    assert calls == ["P01"]


def test_a_closed_public_day_with_no_saved_run_is_paused_and_says_why(tmp_path):
    calls = []
    out = make(tmp_path, utc5(2027, 2, 1), calls).answer("visitor-1", {"id": "P99"})
    assert out["mode"] == "paused" and out["why"] == "public_not_open"
    assert calls == []


def test_the_page_can_say_when_the_public_door_opens(tmp_path):
    s = make(tmp_path, utc5(2027, 2, 1), [])
    assert s.public_window() == {"first_day": "2027-03-11", "last_day": "2027-03-24", "open_now": False,
                                 "daily_cap_dollars": 0.16}


def test_the_money_report_names_the_public_days():
    m = {"judge_used": 0.0, "judge_left": 4.0, "judge_overflow": 0.0, "public_used": 0.0, "public_left": 2.25,
         "public_today": 0.0, "total": 0.0, "hard_stop": 12.0}
    text = serve.money_report(m)
    assert "2027-03-11" in text and "2027-03-24" in text


def test_the_day_cap_counts_utc_minus_5_days_so_14_days_cost_at_most_14_caps(tmp_path):
    # 11 Mar 2027 00:00 to 24 Mar 23:59 UTC-5 touches 15 UTC days; a UTC cap would allow 15 x 0.16 = 2.40
    s = make(tmp_path, 0, [])
    s.ledger.add(0.15, utc5(2027, 3, 11, 20, 0), "earlier", door="public")  # 01:00 UTC on 12 Mar
    assert s.ledger.spent_today(utc5(2027, 3, 11, 23, 0)) == pytest.approx(0.15)
    assert s.ledger.spent_today(utc5(2027, 3, 12, 1, 0)) == 0.0
