"""Two doors on the live money.

The rules ask that judges can test the Project "without any restriction" until judging ends. So a request with
the right judge code always gets a live answer while the judge share and the hard stop allow it. A request with
no code (or a wrong one) goes through the public door: live under the public daily cap, then a saved real run.
No page, no network: live calls are a fake function.
"""
import json
import logging
import threading
import time
from pathlib import Path

import pytest

from engine import serve
from engine.serve import Server

PAIR = {"id": "P01"}
SAVED = {"P01": {"verdict": "on_list", "run": "live-20270101-120000", "date": "2027-01-01"}}
CODE = "judge-code-for-tests-only-7f3a"


class Clock:
    def __init__(self, t=1_800_000_000.0):  # a fixed UTC time, at the start of an hour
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


def make(tmp_path, live, clock=None, saved=SAVED, judge_code=CODE, **kw):
    kw.setdefault("public_first_day", None)  # these tests check money, not the public days
    kw.setdefault("public_last_day", None)   # (tests/test_public_days.py checks those)
    return Server(tmp_path / "spend.jsonl", saved_runs=saved, live_fn=live, clock=clock or Clock(),
                  judge_code=judge_code, **kw)


def rows(tmp_path):
    return [json.loads(x) for x in (tmp_path / "spend.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]


# the money numbers

def test_the_app_money_splits_into_a_judge_share_and_a_public_share():
    assert serve.JUDGE_SHARE_DOLLARS == 4.00
    assert serve.PUBLIC_SHARE_DOLLARS == 2.25
    assert serve.JUDGE_SHARE_DOLLARS + serve.PUBLIC_SHARE_DOLLARS == pytest.approx(serve.PUBLIC_BUDGET_DOLLARS)
    assert serve.PUBLIC_BUDGET_DOLLARS == 6.25
    assert serve.HARD_STOP_DOLLARS == 12.00


def test_the_public_daily_cap_times_the_public_days_stays_inside_the_public_share():
    assert serve.PUBLIC_DAILY_CAP_DOLLARS == 0.16
    assert serve.PUBLIC_DAILY_CAP_DOLLARS * serve.LIVE_DAYS <= serve.PUBLIC_SHARE_DOLLARS
    assert not hasattr(serve, "DAILY_CAP_DOLLARS")  # the old $0.20 cap for everyone is gone


def test_the_judge_code_comes_from_an_environment_variable_with_no_default(monkeypatch, tmp_path):
    assert serve.JUDGE_CODE_ENV == "CROSSED_PAIR_JUDGE_CODE"
    monkeypatch.setenv(serve.JUDGE_CODE_ENV, CODE)
    s = Server(tmp_path / "spend.jsonl", saved_runs=SAVED, live_fn=live_ok(), clock=Clock(),
               public_daily_cap=0.0, public_first_day=None, public_last_day=None)  # the public door is shut, so only the code can open a live answer
    assert s.answer("v", PAIR, code=CODE)["mode"] == "live"
    src = open(serve.__file__, encoding="utf-8").read()
    assert CODE not in src


# the judge door

def test_a_judge_gets_a_live_answer_past_the_public_daily_cap(tmp_path):
    s = make(tmp_path, live_ok(), public_daily_cap=0.05, estimate=0.05)
    s.ledger.add(0.05, s.clock(), "earlier", door="public")
    assert s.answer("public-visitor", PAIR)["mode"] == "saved"
    out = s.answer("judge", PAIR, code=CODE)
    assert out["mode"] == "live"
    assert out["door"] == "judge"


def test_a_judge_has_no_limit_per_visitor(tmp_path):
    s = make(tmp_path, live_ok(), per_visitor_per_hour=2)
    modes = [s.answer("judge", PAIR, code=CODE)["mode"] for _ in range(8)]
    assert modes == ["live"] * 8


def test_a_judge_waits_for_a_slot_instead_of_a_saved_run(tmp_path):
    s = make(tmp_path, live_ok(sleep=0.3), max_live_at_once=1, judge_wait_seconds=5, per_visitor_per_hour=100)
    outs = []
    threads = [threading.Thread(target=lambda i=i: outs.append(s.answer(f"j{i}", PAIR, code=CODE))) for i in range(3)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert [o["mode"] for o in outs] == ["live"] * 3


def test_a_judge_still_gets_a_live_answer_when_the_wait_runs_out(tmp_path, caplog):
    s = make(tmp_path, live_ok(sleep=0.4), max_live_at_once=1, judge_wait_seconds=0.05)
    outs = []
    with caplog.at_level(logging.WARNING, logger="crossed_pair.serve"):
        threads = [threading.Thread(target=lambda i=i: outs.append(s.answer(f"j{i}", PAIR, code=CODE)))
                   for i in range(2)]
        [t.start() for t in threads]
        [t.join() for t in threads]
    assert [o["mode"] for o in outs] == ["live", "live"]
    assert "over the slot limit" in caplog.text


def test_the_public_door_leaves_one_slot_free_for_judges(tmp_path):
    assert serve.SLOTS_KEPT_FOR_JUDGES == 1
    s = make(tmp_path, live_ok(sleep=0.3), max_live_at_once=2, per_visitor_per_hour=100, judge_wait_seconds=0)
    outs = {}
    pub = [threading.Thread(target=lambda i=i: outs.__setitem__(f"p{i}", s.answer(f"p{i}", PAIR))) for i in range(3)]
    [t.start() for t in pub]
    time.sleep(0.05)
    judge = s.answer("judge", PAIR, code=CODE)
    [t.join() for t in pub]
    assert sum(o["mode"] == "live" for o in outs.values()) == 1
    assert judge["mode"] == "live"


def test_when_the_judge_share_is_spent_the_judge_gets_a_saved_run_that_says_so(tmp_path):
    calls = []
    s = make(tmp_path, live_ok(calls=calls), judge_share=0.10, public_share=0.0, estimate=0.05)
    s.ledger.add(0.08, s.clock(), "earlier", door="judge")
    out = s.answer("judge", PAIR, code=CODE)
    assert out["mode"] == "saved"
    assert out["door"] == "judge"
    assert out["why"] == "judge_share_spent"
    assert calls == []


def test_the_judge_door_never_spends_past_the_hard_stop(tmp_path):
    calls = []
    s = make(tmp_path, live_ok(calls=calls), hard_stop=1.00, estimate=0.05, prior_spend=0.97)
    out = s.answer("judge", PAIR, code=CODE)
    assert out["mode"] == "saved"
    assert out["why"] == "hard_stop"
    assert calls == []


def test_many_judges_at_once_never_pass_the_judge_share(tmp_path):
    s = make(tmp_path, live_ok(cost=0.05, sleep=0.02), judge_share=0.20, public_share=0.0, estimate=0.05,
             max_live_at_once=50)
    outs = []
    threads = [threading.Thread(target=lambda i=i: outs.append(s.answer(f"j{i}", PAIR, code=CODE))) for i in range(20)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sum(o["mode"] == "live" for o in outs) == 4
    assert s.ledger.money(s.clock())["judge_used"] <= 0.20 + 1e-9


# the public door

def test_no_code_means_the_public_door_and_the_reply_says_live_or_saved(tmp_path):
    s = make(tmp_path, live_ok(cost=0.05), public_daily_cap=0.07, estimate=0.05)
    first = s.answer("v", PAIR)
    second = s.answer("v", PAIR)
    assert (first["door"], first["mode"]) == ("public", "live")
    assert (second["door"], second["mode"]) == ("public", "saved")
    assert second["why"] == "day_cap"  # paused words: the day cap has its own reason


def test_the_public_share_holds_across_days(tmp_path):
    clock = Clock()
    s = make(tmp_path, live_ok(), clock=clock, public_share=0.10, estimate=0.05)
    s.ledger.add(0.08, clock() - 5 * 86_400, "earlier", door="public")
    assert s.answer("v", PAIR)["mode"] == "saved"


def test_judge_spend_does_not_use_up_the_public_daily_cap(tmp_path):
    s = make(tmp_path, live_ok(cost=0.05), public_daily_cap=0.07, estimate=0.05)
    for _ in range(3):
        s.answer("judge", PAIR, code=CODE)
    assert s.answer("v", PAIR)["mode"] == "live"


# the code

def test_a_wrong_code_gets_the_public_door_not_an_error(tmp_path):
    s = make(tmp_path, live_ok())
    out = s.answer("v", PAIR, code="not-the-code")
    assert out["door"] == "public"
    assert out["mode"] == "live"


def test_more_than_ten_wrong_codes_in_an_hour_shut_the_judge_door_for_that_visitor_until_the_hour_ends(tmp_path):
    assert serve.WRONG_CODES_PER_HOUR == 10
    clock = Clock()
    s = make(tmp_path, live_ok(), clock=clock, per_visitor_per_hour=1000)
    for _ in range(11):
        s.answer("guesser", PAIR, code="wrong")
    assert s.answer("guesser", PAIR, code=CODE)["door"] == "public"
    assert s.answer("someone-else", PAIR, code=CODE)["door"] == "judge"
    clock.t += 3_600
    assert s.answer("guesser", PAIR, code=CODE)["door"] == "judge"


def test_ten_wrong_codes_are_still_allowed(tmp_path):
    s = make(tmp_path, live_ok(), per_visitor_per_hour=1000)
    for _ in range(10):
        s.answer("typo", PAIR, code="wrong")
    assert s.answer("typo", PAIR, code=CODE)["door"] == "judge"


def test_with_no_secret_set_the_judge_door_is_closed_and_one_warning_is_logged(monkeypatch, tmp_path, caplog):
    monkeypatch.delenv(serve.JUDGE_CODE_ENV, raising=False)
    with caplog.at_level(logging.WARNING, logger="crossed_pair.serve"):
        s = Server(tmp_path / "spend.jsonl", saved_runs=SAVED, live_fn=live_ok(), clock=Clock())
        out = s.answer("v", PAIR, code="")
        s.answer("v", PAIR, code="anything")
    assert out["door"] == "public"
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "judge door is closed" in warnings[0].getMessage()


def test_the_code_is_never_logged_and_never_written_to_the_ledger(tmp_path, caplog):
    def boom(pair):
        raise RuntimeError("HTTP 500 from the model")
    with caplog.at_level(logging.DEBUG):
        s = make(tmp_path, live_ok())
        s.answer("v", PAIR, code=CODE)
        s.answer("v", PAIR, code=CODE + "x")
        s2 = make(tmp_path, boom)
        s2.answer("v", PAIR, code=CODE)
    assert CODE not in caplog.text
    assert CODE not in (tmp_path / "spend.jsonl").read_text(encoding="utf-8")


def test_the_code_is_read_from_a_header_or_the_json_body_never_the_query_string():
    assert serve.judge_code_from({"X-Judge-Code": CODE}, {}) == CODE
    assert serve.judge_code_from({"x-judge-code": CODE}, None) == CODE
    assert serve.judge_code_from({}, {"judge_code": CODE}) == CODE
    assert serve.judge_code_from({}, {"pair": "P01"}) is None
    assert serve.judge_code_from({"Referer": f"https://x/?judge_code={CODE}"}, {}) is None


def test_the_code_check_uses_a_constant_time_compare():
    src = open(serve.__file__, encoding="utf-8").read()
    assert "hmac.compare_digest" in src


# the ledger

def test_each_row_says_which_door_it_used(tmp_path):
    s = make(tmp_path, live_ok(cost=0.01))
    s.answer("v", PAIR)
    s.answer("j", PAIR, code=CODE)
    assert [r["door"] for r in rows(tmp_path)] == ["public", "judge"]


def test_one_function_returns_both_shares_and_todays_public_spend(tmp_path):
    clock = Clock()
    s = make(tmp_path, live_ok(), clock=clock, judge_share=4.00, public_share=2.25)
    s.ledger.add(0.30, clock(), "j", door="judge")
    s.ledger.add(0.04, clock(), "p", door="public")
    s.ledger.add(0.50, clock() - 2 * 86_400, "p", door="public")
    m = s.ledger.money(clock())
    assert m["judge_used"] == pytest.approx(0.30)
    assert m["judge_left"] == pytest.approx(3.70)
    assert m["public_used"] == pytest.approx(0.54)
    assert m["public_left"] == pytest.approx(1.71)
    assert m["public_today"] == pytest.approx(0.04)


def test_the_money_report_says_low_when_the_judge_share_left_is_under_one_dollar():
    assert serve.LOW_JUDGE_SHARE_DOLLARS == 1.00
    low = serve.money_report({"judge_used": 3.10, "judge_left": 0.90, "public_used": 1.0, "public_left": 1.25,
                              "public_today": 0.05, "total": 4.10, "hard_stop": 12.0})
    ok = serve.money_report({"judge_used": 1.0, "judge_left": 3.0, "public_used": 1.0, "public_left": 1.25,
                             "public_today": 0.05, "total": 2.0, "hard_stop": 12.0})
    assert low.splitlines()[0].startswith("LOW")
    assert ok.splitlines()[0].startswith("OK")
    assert "0.90" in low


# our own fault

def test_an_unreadable_ledger_still_gives_a_judge_a_live_answer_and_logs_it(tmp_path, caplog):
    (tmp_path / "spend.jsonl").write_text("{not json\n", encoding="utf-8")
    with caplog.at_level(logging.ERROR, logger="crossed_pair.serve"):
        s = make(tmp_path, live_ok())
        judge = s.answer("j", PAIR, code=CODE)
        public = s.answer("v", PAIR)
    assert judge["mode"] == "live"
    assert public["mode"] == "saved"
    assert public["why"] == "ledger_fault"
    assert "ledger" in caplog.text


def test_an_unreadable_ledger_still_keeps_the_judge_door_inside_the_hard_stop(tmp_path):
    (tmp_path / "spend.jsonl").write_text("{not json\n", encoding="utf-8")
    s = make(tmp_path, live_ok(cost=0.40), hard_stop=1.00, estimate=0.40)
    modes = [s.answer("j", PAIR, code=CODE)["mode"] for _ in range(4)]
    assert modes == ["live", "live", "saved", "saved"]


def test_the_money_command_prints_low_first_from_the_files_on_disk(tmp_path, capsys):
    from tools import money
    app = tmp_path / "app-spend.jsonl"
    tests = tmp_path / "ledger.jsonl"
    app.write_text(json.dumps({"t": 0, "day": 0, "dollars": 3.20, "who": "x", "door": "judge"}) + "\n", encoding="utf-8")
    tests.write_text(json.dumps({"dollars": 1.50}) + "\n", encoding="utf-8")
    assert money.main(["--app-ledger", str(app), "--test-ledger", str(tests)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("LOW")
    assert "4.70" in out[-1]  # 3.20 app + 1.50 tests, against the hard stop


# judges first, also on leftover money

def test_when_the_judge_share_is_spent_a_judge_takes_from_what_is_left_of_the_public_share(tmp_path):
    s = make(tmp_path, live_ok(cost=0.05), judge_share=0.10, public_share=0.50, estimate=0.05)
    s.ledger.add(0.10, s.clock(), "earlier", door="judge")
    out = s.answer("judge", PAIR, code=CODE)
    assert (out["door"], out["mode"]) == ("judge", "live")
    assert rows(tmp_path)[-1]["share"] == "public"
    m = s.ledger.money(s.clock())
    assert m["judge_overflow"] == pytest.approx(0.05)
    assert m["public_left"] == pytest.approx(0.45)


def test_a_judge_has_no_daily_cap_on_the_leftover_public_money(tmp_path):
    s = make(tmp_path, live_ok(cost=0.05), judge_share=0.0, public_share=1.00, public_daily_cap=0.07, estimate=0.05)
    modes = [s.answer("judge", PAIR, code=CODE)["mode"] for _ in range(5)]
    assert modes == ["live"] * 5


def test_with_both_shares_spent_the_judge_gets_a_saved_run_that_says_so(tmp_path):
    calls = []
    s = make(tmp_path, live_ok(calls=calls), judge_share=0.10, public_share=0.10, estimate=0.05)
    s.ledger.add(0.10, s.clock() - 86_400, "earlier", door="judge")
    s.ledger.add(0.08, s.clock() - 86_400, "earlier", door="public")
    out = s.answer("judge", PAIR, code=CODE)
    assert out["mode"] == "saved"
    assert out["why"] == "judge_share_spent"
    assert calls == []


def test_the_public_door_never_takes_judge_money(tmp_path):
    s = make(tmp_path, live_ok(), judge_share=4.00, public_share=0.10, estimate=0.05)
    s.ledger.add(0.08, s.clock() - 86_400, "earlier", door="public")
    out = s.answer("v", PAIR)
    assert (out["door"], out["mode"], out["why"]) == ("public", "saved", "spend_cap")


def test_judge_overflow_counts_against_the_public_share(tmp_path):
    s = make(tmp_path, live_ok(cost=0.05), judge_share=0.05, public_share=0.10, estimate=0.05)
    s.answer("judge", PAIR, code=CODE)   # from the judge share
    s.answer("judge", PAIR, code=CODE)   # overflow: from the public share
    out = s.answer("v", PAIR)            # 0.05 overflow + 0.05 more would pass 0.10? no: exactly 0.10, allowed
    assert out["mode"] == "live"
    out = s.answer("v2", PAIR)
    assert (out["mode"], out["why"]) == ("saved", "spend_cap")


def test_judge_overflow_does_not_use_the_public_daily_cap(tmp_path):
    s = make(tmp_path, live_ok(cost=0.05), judge_share=0.0, public_share=1.00, public_daily_cap=0.07, estimate=0.05)
    s.answer("judge", PAIR, code=CODE)
    s.answer("judge", PAIR, code=CODE)
    assert s.answer("v", PAIR)["mode"] == "live"


def test_many_judges_and_visitors_at_once_never_pass_the_app_money(tmp_path):
    s = make(tmp_path, live_ok(cost=0.05, sleep=0.02), judge_share=0.10, public_share=0.10, public_daily_cap=1.0,
             estimate=0.05, max_live_at_once=50, per_visitor_per_hour=100)
    outs = []
    threads = [threading.Thread(target=lambda i=i: outs.append(s.answer(f"j{i}", PAIR, code=CODE if i % 2 else None)))
               for i in range(30)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    m = s.ledger.money(s.clock())
    assert m["judge_used"] + m["judge_overflow"] + m["public_used"] <= 0.20 + 1e-9
    assert sum(o["mode"] == "live" for o in outs) == 4
    assert m["public_used"] + m["judge_overflow"] <= 0.10 + 1e-9


def test_the_money_report_shows_the_judge_overflow_on_its_own_line():
    rep = serve.money_report({"judge_used": 4.0, "judge_left": 0.0, "judge_overflow": 0.35, "public_used": 1.0,
                              "public_left": 0.90, "public_today": 0.05, "total": 5.35, "hard_stop": 12.0})
    assert any(line.startswith("judge overflow") and "0.35" in line for line in rep.splitlines())


def test_the_estimate_per_answer_covers_the_dearest_full_answer_of_the_first_test():
    # P01 cost $0.0217 for the verdict plus $0.0071 for the pin map = $0.0288.
    # Later the same day: back to $0.05 while the notes check adds a call; then the new dearest plus 10%.
    assert serve.ESTIMATE_PER_ANSWER == 0.045
    assert serve.ESTIMATE_PER_ANSWER >= 0.0288
    # at $0.05 one live public answer fits the $0.07 day cap; a second that day gets a saved run
    assert serve.ESTIMATE_PER_ANSWER <= serve.PUBLIC_DAILY_CAP_DOLLARS + 1e-9


def test_setting_check_takes_the_printed_dod_for_p67_and_refuses_a_made_up_one():
    import json
    from tools.first_test import setting_check
    p67 = [json.loads(l) for l in open(Path(__file__).resolve().parent.parent / "data" / "pairs-third.jsonl", encoding="utf-8") if '"P67"' in l][0]
    assert setting_check(p67, {"setting": "DoD 80% or lower"}) == "ok"
    assert setting_check(p67, {"setting": None}) == "ok"
    assert setting_check(p67, {"setting": "Battery Setup 0"}) == "fault"
    other = [json.loads(l) for l in open(Path(__file__).resolve().parent.parent / "data" / "pairs-third.jsonl", encoding="utf-8") if '"P66"' in l][0]
    assert setting_check(other, {"setting": "DoD 80%"}) == "fault"
