"""Two server rules found in the host rehearsal:
1. A setting PUBLIC_FIRST_DAY (env) keeps live AI closed for everyone but the judge code until that day. Not set or
   not a date: the built-in day (11 Mar 2027), never open. LOCAL_OPEN=1 (only the local .dev.vars) opens it.
2. No Nebius key on the host: the paid step is never tried, no money is reserved or counted, and the reply says why
   ("no_key"). Before, the missing client crashed inside the paid step and the ledger counted the whole estimate."""
import datetime as dt

from engine import serve
from engine.serve import Server
from host import flow

CODE = "judge-code-for-tests-only-7f3a"
PAIR = {"id": "web"}


def utc5(y, m, d, hh=12):
    return dt.datetime(y, m, d, hh, tzinfo=serve.DAY_ZONE).timestamp()


def test_the_start_day_setting():
    assert flow.door_days({}.get) == {"public_first_day": dt.date(2027, 3, 11)}
    assert flow.door_days({"PUBLIC_FIRST_DAY": "2027-03-11"}.get) == {"public_first_day": dt.date(2027, 3, 11)}
    assert flow.door_days({"PUBLIC_FIRST_DAY": "2027-02-01"}.get) == {"public_first_day": dt.date(2027, 2, 1)}
    for bad in ("", "soon", "2027-13-40", "none"):  # never open by a typing slip
        assert flow.door_days({"PUBLIC_FIRST_DAY": bad}.get) == {"public_first_day": dt.date(2027, 3, 11)}, bad
    assert flow.door_days({"LOCAL_OPEN": "1"}.get) == {"public_first_day": None, "public_last_day": None}


def test_the_host_reads_the_setting():
    from pathlib import Path
    src = (Path(flow.__file__).parent / "entry.py").read_text(encoding="utf-8")
    assert "flow.door_days(" in src


def test_before_the_start_day_only_the_judge_code_reaches_live(tmp_path):
    calls = []

    def live(pair):
        calls.append(1)
        return {"verdict": "x"}, 0.01
    days = flow.door_days({"PUBLIC_FIRST_DAY": "2027-03-11"}.get)
    s = Server(tmp_path / "s.jsonl", {}, live, lambda: utc5(2027, 3, 10), judge_code=CODE, **days)
    assert s.answer("v", PAIR)["why"] == "public_not_open" and calls == []
    assert s.answer("v", PAIR, code="wrong")["why"] == "public_not_open" and calls == []
    assert s.answer("v", PAIR, code=CODE)["mode"] == "live" and calls == [1]
    s.clock = lambda: utc5(2027, 3, 11)
    assert s.answer("w", PAIR)["mode"] == "live"


def test_no_key_says_so_and_counts_no_money(tmp_path):
    s = flow.make_server(None, tmp_path / "s.jsonl", lambda: utc5(2027, 3, 1), {}, {}, judge_code=CODE)
    s.find_rows = None
    s.live_fn = lambda pair: (_ for _ in ()).throw(AssertionError("the paid step ran with no key"))
    out = s.answer("v", PAIR, code=CODE)
    assert out["mode"] == "paused" and out["why"] == "no_key"
    assert s.ledger.money(utc5(2027, 3, 1))["judge_used"] == 0.0
