"""faults the walk found, and the money caps under two calls at once."""
import threading
from pathlib import Path

from engine import present, serve

APP = Path(__file__).resolve().parents[1] / "app"


def no_manual(inv, bat, missing):
    return {"wires_answer": "papers_silent", "wires": None, "a_port": None, "b_port": None, "calls": [],
            "reason": f"We hold no manual for {missing}.", "manuals": {"a": None, "b": None}}, \
        {"inverter": {"brand": inv[0], "model": inv[1]}, "battery": {"brand": bat[0], "model": bat[1]}}


# The walk "typing mistake": Discover HELOIS ended in "We hold no manual". A held model close to it is offered.

def test_a_model_with_a_typing_mistake_gets_did_you_mean():
    cable, pair = no_manual(("Solis", "S6-EH2P LV"), ("Discover", "HELOIS"), "Discover HELOIS")
    v = present.cable_view(cable, pair)
    assert v["kind"] == "no_manual"
    assert v["maybe"] == [{"side": "battery", "brand": "Discover", "model": "HELIOS"}]


def test_a_brand_we_do_not_hold_gets_no_guess():
    cable, pair = no_manual(("Sungrow", "SH5.0RS"), ("Pylontech", "US3000C"), "Sungrow SH5.0RS")
    assert "maybe" not in present.cable_view(cable, pair)


def test_the_page_offers_the_guess_as_a_button():
    js = (APP / "app.js").read_text(encoding="utf-8")
    assert "v.maybe" in js and "Did you mean" in js


# A second user cannot spend our credit: the daily cap and the total cap stop a call ON THE SERVER, also
# when two calls come at the same moment. Each case leaves room for exactly one call; two callers start together.

import json  # noqa: E402
import urllib.request  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402

import pytest  # noqa: E402

from tools import dev_server  # noqa: E402

PAIR = {"id": "P01", "inverter": {"brand": "Victron Energy", "model": "MultiPlus-II 48/5000"},
        "battery": {"brand": "Deye", "model": "SE-G5.1 Pro-B"}}
SAVED = {"P01": {"verdict": "on_list", "run": "saved"}}
T = 1_800_000_000.0


def two_at_once(tmp_path, judge=False, **kw):
    calls, gate = [], threading.Barrier(2)

    def live(pair):
        calls.append(1)
        threading.Event().wait(0.2)  # the paid call takes a while, so both callers are inside at the same time
        return {"verdict": "on_list"}, 0.05

    s = serve.Server(tmp_path / "spend.jsonl", saved_runs=SAVED, live_fn=live, clock=lambda: T,
                     judge_code="code" if judge else None, public_first_day=None, public_last_day=None,
                     estimate=0.05, per_visitor_per_hour=100, max_live_at_once=10, **kw)
    outs = []

    def go(i):
        gate.wait()
        outs.append(s.answer(f"10.0.0.{i}", PAIR, code="code" if judge else None))

    th = [threading.Thread(target=go, args=(i,)) for i in range(2)]
    [t.start() for t in th]
    [t.join() for t in th]
    return s, calls, sorted(o["mode"] for o in outs), [o.get("why") for o in outs if o["mode"] != "live"]


@pytest.mark.parametrize("room", ["daily", "total", "public_share"])
def test_two_calls_at_the_same_moment_with_room_for_one_make_one_paid_call(tmp_path, room):
    kw = {"daily": dict(public_daily_cap=0.05), "total": dict(hard_stop=0.05),
          "public_share": dict(public_share=0.05)}[room]
    s, calls, modes, whys = two_at_once(tmp_path, **kw)
    assert len(calls) == 1 and modes == ["live", "saved"], (room, modes, whys)
    assert s.ledger.spent_total() <= 0.05 + 1e-9


def test_the_total_cap_also_stops_a_judge_at_the_same_moment(tmp_path):
    s, calls, modes, whys = two_at_once(tmp_path, judge=True, hard_stop=0.05)
    assert len(calls) == 1 and modes == ["live", "saved"] and whys == ["hard_stop"]


def test_spent_money_from_an_earlier_day_still_counts_against_the_total_cap(tmp_path):
    s, calls, modes, whys = two_at_once(tmp_path, hard_stop=0.06, prior_spend=0.04)
    assert calls == [] and modes == ["saved", "saved"] and whys == ["hard_stop", "hard_stop"]


def test_two_web_requests_at_the_same_moment_pass_the_cap_once(tmp_path, monkeypatch):
    """The same through the app's own web door (tools/dev_server.py Handler, POST /api/answer)."""
    calls = []

    def live(pair):
        calls.append(1)
        threading.Event().wait(0.2)
        return {"verdict": "on_list"}, 0.05

    monkeypatch.setattr(dev_server, "SERVER", serve.Server(
        tmp_path / "spend.jsonl", saved_runs={"web": SAVED["P01"]}, live_fn=live, clock=lambda: T, judge_code=None,
        public_first_day=None, public_last_day=None, estimate=0.05, public_daily_cap=0.05, per_visitor_per_hour=100))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), dev_server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/api/answer"
    body = json.dumps({k: PAIR[k] for k in ("inverter", "battery")}).encode()
    gate, outs = threading.Barrier(2), []

    def post():
        gate.wait()
        req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
        outs.append(json.loads(urllib.request.urlopen(req, timeout=10).read())["mode"])

    th = [threading.Thread(target=post) for _ in range(2)]
    [t.start() for t in th]
    [t.join() for t in th]
    httpd.shutdown()
    assert len(calls) == 1 and sorted(outs) == ["live", "saved"]


# Ready for the host: the pack holds what the reader sends for every row the app holds.

from tools import pack_host  # noqa: E402


def test_the_pack_check_names_a_page_the_pack_lacks(tmp_path):
    if not (pack_host.RAW / "manuals").exists():
        pytest.skip("the papers are not in git")
    assert len(pack_host.missing(tmp_path)) > 10  # an empty pack lacks every paper


def test_the_host_pack_holds_every_page_the_reader_sends_first_and_fits_the_free_limit():
    man = pack_host.OUT / "manifest.json"
    if not man.exists():
        pytest.skip("no pack built here: python tools/pack_host.py")
    assert pack_host.missing() == []
    assert json.loads(man.read_text(encoding="utf-8"))["total"] < pack_host.FREE_LIMIT


def test_a_different_model_number_is_not_a_typing_mistake():
    """Pylontech US5000 is a real battery of its own; offering US3000C would draw the wrong cable."""
    cable, pair = no_manual(("Easun", "ISolar SMG II 5.5KW"), ("Pylontech", "US5000"), "Pylontech US5000")
    assert "maybe" not in present.cable_view(cable, pair)
