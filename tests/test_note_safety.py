"""The maker's notes decide before any cable.

A note that rules the pair out gives no cable and no paid cable call, the same as the row's own "no".
A note that sets a condition is shown as printed, with its mark and page, beside the drawing.
Notes that could not be settled are said plainly, with the page to read, and never look like a plain yes.
Every model reply here is made up, or rebuilt from the saved fields of a real earlier run: no AI call.
"""
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from engine import confirm, notes
from engine.client import CostMeter
from engine.notes import NOTES_RULES

ROOT = Path(__file__).resolve().parents[1]
PAIR = {"inverter": {"brand": "Goodwe", "model": "GW-ES"}, "battery": {"brand": "Pylontech", "model": "US3000C"}}
PAGE_PAIR = {"inverter": {"brand": "Luxpower", "model": "LXP 3-6K"}, "battery": {"brand": "Pylontech", "model": "US3000C"}}
LIST = "pylontech-2.38"
NOTE = next(n for n in notes.collect_notes(LIST) if n["mark"] == "a")  # a lettered note, as printed on page 3
SAVED = ["live-20261225-073442", "live-20261225-080016"]  # the runs whose notes answers are in results/notes-replay


def reply(effect, words=None):
    return json.dumps({"row": "", "row_marks": [], "effect": effect, "note_words": words, "reason": "made up"})


class Client:
    """The notes question gets the given reply. Any other question is a cable question: counted, and answered
    with "papers_silent" (no pins), so a drawn cable here means the cable question was asked."""

    def __init__(self, notes_reply):
        self.notes_reply = notes_reply
        self.meter = CostMeter()
        self.cable_calls = 0
        self.notes_calls = 0

    def chat(self, model, messages, **kw):
        if messages and messages[0].get("content") == NOTES_RULES:
            self.notes_calls += 1
            return {"text": self.notes_reply, "cost": {}, "cut": False}
        self.cable_calls += 1
        return {"text": json.dumps({"a_ports": [], "b_ports": [], "wires_answer": "papers_silent", "wires": None}),
                "cost": {}, "cut": False}


@pytest.fixture(autouse=True)
def cable_reads(monkeypatch):
    """Counts every call of the cable reader, the step that holds the paid cable question."""
    seen = []

    def read(client, pair, link=None):
        seen.append(pair)
        return {"wires_answer": "papers_silent", "wires": None, "calls": [], "reason": "test reader"}
    monkeypatch.setattr(confirm, "read_cable", read)
    return seen


def _row():
    return next(r for r in confirm.find_rows(PAIR, [LIST])["rows"] if r.get("can_confirm"))


# the engine

def test_a_note_that_forbids_gives_no_cable_and_no_cable_call(cable_reads):
    c = Client(reply("forbids", NOTE["text"]))
    out = confirm.answer_confirmed(c, PAIR, [LIST], _row()["ref"])
    assert out["verdict"] == "excluded"
    assert out["cable"]["wires_answer"] == "not_drawn" and out["cable_view"]["kind"] == "not_drawn"
    assert cable_reads == []
    shown = out["row_view"]["notes"]
    assert [(n["page"], n["mark"], n["text"]) for n in shown] == [(NOTE["page"], NOTE["mark"], NOTE["text"])]


def test_a_condition_is_shown_as_printed_with_its_mark_and_page(cable_reads):
    c = Client(reply("limits", NOTE["text"]))
    out = confirm.answer_confirmed(c, PAIR, [LIST], _row()["ref"])
    assert out["verdict"] == "on_list" and out["condition"] == NOTE["text"]
    assert [(n["page"], n["mark"], n["text"]) for n in out["row_view"]["notes"]] == \
        [(NOTE["page"], NOTE["mark"], NOTE["text"])]
    assert len(cable_reads) == 1


@pytest.mark.parametrize("notes_reply", [reply("unclear"), "not json at all", reply("limits", "words in no note")])
def test_notes_not_settled_say_so_with_the_page(notes_reply):
    out = confirm.answer_confirmed(Client(notes_reply), PAIR, [LIST], _row()["ref"])
    assert out["verdict"] == "papers_silent"
    pages = sorted({n["page"] for n in notes.collect_notes(LIST)})
    assert out["reason"].startswith(confirm.NOTES_NOT_SETTLED)
    assert all(str(p) in out["reason"] for p in pages)


def test_the_pages_to_read_hold_only_the_notes_the_model_was_asked_about():
    """BYD's numbered lines are page titles ("1 Minimum Configuration List ..."), so no BYD page is sent; the
    Pylontech list sends its two notes pages."""
    for d in ("byd-lvs-1.11", "pylontech-2.38"):
        if not (ROOT / "data").exists():
            pytest.skip("no data")
    assert confirm.notes_to_read("byd-lvs-1.11") == []
    assert confirm.notes_to_read("pylontech-2.38") == [3, 8]
    assert any(n["mark"] == "1" for n in notes.collect_notes("byd-lvs-1.11"))  # the titles that are left out


def test_the_no_list_path_has_no_notes_to_miss():
    """answer_no_list asks no notes question: no row was confirmed, so no list note is about this pair. Its page
    says that no maker names the pair."""
    c = Client(reply("forbids", NOTE["text"]))
    out = confirm.answer_no_list(c, PAIR, [LIST])
    assert out["verdict"] == "no_list" and out["caveat"] == confirm.NO_LIST_CAVEAT


def test_the_own_manual_path_runs_the_same_notes_step():
    """A person's own file changes only the cable reader: a forbidding note still stops it before it runs."""
    read = []
    c = Client(reply("forbids", NOTE["text"]))
    out = confirm.answer_confirmed(c, PAIR, [LIST], _row()["ref"],
                                   reader=lambda *a, **k: read.append(1) or {"wires_answer": "map", "calls": []})
    assert out["verdict"] == "excluded" and read == []


# the host's own path (host/flow.py), the same steps as the real host

def _host(client, tmp_path):
    from host import flow
    from tools.first_test import BYD_FAMILY, LISTS_BY_MAKER
    return flow, flow.make_server(client, tmp_path / "l.jsonl", time.time, LISTS_BY_MAKER, BYD_FAMILY,
                                  judge_code=None, public_first_day=None, public_last_day=None,
                                  per_visitor_per_hour=1000)


def test_the_host_path_gives_no_cable_for_a_forbidding_note(tmp_path, cable_reads):
    c = Client(reply("forbids", NOTE["text"]))
    flow, srv = _host(c, tmp_path)
    ans = flow.walk(srv, "t", PAIR)["answer"]
    assert ans["verdict"] == "excluded" and ans["cable_view"]["kind"] == "not_drawn" and cable_reads == []
    assert ans["row_view"]["notes"][0]["text"] == NOTE["text"]


# The saved model replies quote the makers' papers, so they are not in the public copy: there these tests skip.
HAVE_SAVED = all((ROOT / "results" / "first-test" / run / "q1.jsonl").exists() for run in SAVED)


def _saved():
    """Each saved real notes answer that held a condition or a rule out, with its pair (results/notes-replay)."""
    pairs = {}
    if not HAVE_SAVED:
        return []
    for run in SAVED:
        for line in (ROOT / "results" / "first-test" / run / "q1.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            pairs[(run, r["pair"])] = {"inverter": r["inverter"], "battery": r["battery"]}
    seen = {}
    for f in sorted((ROOT / "results" / "notes-replay").glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("condition") or r.get("after") == "excluded":
                seen[(r["run"], r["pair"])] = r
    return [(k, pairs[k], r) for k, r in sorted(seen.items())]


SAVED_CASES = _saved()


@pytest.mark.skipif(not HAVE_SAVED, reason="the saved model replies are not in this copy")
def test_the_saved_cases_are_all_here():
    assert [k[1] for k, _, _ in SAVED_CASES] == ["P01", "P13", "P16", "P18", "P49"]


@pytest.mark.parametrize("key,pair,rec", SAVED_CASES, ids=[k[1] for k, _, _ in SAVED_CASES])
def test_every_saved_condition_and_rule_out_reaches_the_page(key, pair, rec, tmp_path, cable_reads):
    """The saved reply goes in as it was given. P01 and P13 named a general numbered note, which the notes question
    no longer holds (25 Dec 2026). Since 30 Dec 2026 their first row is Deye's list of other brands' batteries
    (deye-0133), whose notes are all numbered: no notes question is asked, the row's yes and setting stand."""
    words = rec.get("condition")
    c = Client(reply("limits", words) if words else reply("none"))  # a rule out here came from the code's own net
    flow, srv = _host(c, tmp_path)
    ans = flow.walk(srv, "t", pair)["answer"]
    shown = [n["text"] for n in ans["row_view"]["notes"]]
    numbered = words and any(n["mark"] and n["mark"].isdigit() and notes.quote_on_page(words, n["text"])
                             for d in ans["lists"] for n in notes.collect_notes(d))
    if numbered:  # the general numbered notes never go to the model and never make a condition
        assert ans["verdict"] == "on_list" and not ans.get("condition") and ans["setting"]
        assert c.notes_calls == 0
    elif words:
        assert ans["verdict"] == "on_list" and any(notes.quote_on_page(words, t) for t in shown)
        assert all(n.get("page") and n.get("mark") for n in ans["row_view"]["notes"])
    else:
        assert ans["verdict"] == "excluded" and ans["cable_view"]["kind"] == "not_drawn" and cable_reads == []
        assert any(rec["note"] in t for t in shown)


# the page, headless, on the local server with a made up notes reply

playwright = pytest.importorskip("playwright.sync_api")


def stop(proc):
    """Stop the local server and any child of it. In a venv on Windows the started python is a launcher that starts the
    real python as its child, and kill() stops only the launcher."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    proc.kill()
    proc.wait(timeout=30)


def _port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as p:
        try:
            b = p.chromium.launch(headless=True, args=["--mute-audio"])
        except Exception as e:  # no browser installed on this copy
            pytest.skip(f"no headless chromium: {e}")
        yield b
        b.close()


DRAWN_PAIR = {"inverter": {"brand": "Deye", "model": "SUN-5K-SG04LP1-EU"}, "battery": {"brand": "Pylontech", "model": "US3000C"}}
MADE_UP_NOTE = {"doc": "deye-0133", "page": 10, "mark": "b", "text": "Made up note for a layout check: update the "
                "battery firmware before the first start."}


def page_for(browser, tmp_path, notes_reply, width=1366, height=900, pair=None, extra_note=None, skip_rows=0):
    f = tmp_path / "notes-reply.json"
    f.write_text(notes_reply, encoding="utf-8")
    port = _port()
    env = dict(os.environ, LOCAL_NOTES_REPLY=str(f), CROSSED_PAIR_NO_AI="1")
    if extra_note:
        g = tmp_path / "extra-note.json"
        g.write_text(json.dumps(extra_note), encoding="utf-8")
        env["LOCAL_EXTRA_NOTE"] = str(g)
    proc = subprocess.Popen([sys.executable, str(ROOT / "tools" / "dev_server.py"), "--port", str(port)], cwd=ROOT,
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    pg = browser.new_page(viewport={"width": width, "height": height})
    pg.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle")
    for k, side, part in (("ib", "inverter", "brand"), ("im", "inverter", "model"), ("bb", "battery", "brand"),
                          ("bm", "battery", "model")):
        pg.fill(f"#{k}", (pair or PAGE_PAIR)[side][part])
    pg.click("#go")
    pg.wait_for_selector("#yes", timeout=60000)
    for _ in range(skip_rows):  # "No" to a row that is not the one for this check
        pg.click("#no")
        pg.wait_for_timeout(300)
        pg.wait_for_selector("#yes", timeout=60000)
    pg.click("#yes")
    pg.wait_for_selector(".fig.v2", timeout=120000)
    return pg, proc


# The cable step of PAGE_PAIR reads a practice manual that tools/fetch_papers.py does not download: a public copy skips
LUX = ROOT / "data" / "raw" / "manuals" / "cable-test" / "luxpower_lxp_3-6k_hybrid_manual.pdf"
NEEDS_LUX = pytest.mark.skipif(not LUX.is_file(), reason="the practice manual of this pair is not in this copy")

CABLE = ".answer-drawing, .unsure-cut"  # the drawing, or the cut of the pin table when the pins are not sure


def _top_of(pg, sel):
    return pg.evaluate(f"(() => {{ const e = document.querySelector({json.dumps(sel)}); return e ? e.getBoundingClientRect().top + scrollY : null; }})()")


@pytest.mark.parametrize("width,height", [(1366, 900), (390, 844)])
def test_the_page_shows_a_rule_out_with_no_wire(browser, tmp_path, width, height):
    pg, proc = page_for(browser, tmp_path, reply("forbids", NOTE["text"]), width, height)
    try:
        assert pg.query_selector(".connections") is None and pg.query_selector(CABLE) is None
        assert "No cable" in pg.inner_text(".fig.v2 .instrument h1")
        top = pg.inner_text(".fig.v2 .instrument")
        assert NOTE["text"][:40] in top and f"page {NOTE['page']}" in top
    finally:
        pg.close()
        stop(proc)


@pytest.mark.parametrize("width,height", [(1366, 900), (390, 844)])
@NEEDS_LUX
def test_the_page_shows_a_condition_before_the_drawing(browser, tmp_path, width, height):
    pg, proc = page_for(browser, tmp_path, reply("limits", NOTE["text"]), width, height)
    try:
        assert pg.query_selector(CABLE) is not None
        top = pg.inner_text(".fig.v2 .instrument")
        assert NOTE["text"][:40] in top and f"The maker's note {NOTE['mark']}, page {NOTE['page']}" in top
        note, drawing = _top_of(pg, ".row-notes"), _top_of(pg, CABLE)
        assert note is not None and (width > 760 or note < drawing)  # on the phone the note comes first
    finally:
        pg.close()
        stop(proc)


@pytest.mark.parametrize("width,height", [(1366, 900), (390, 844)])
@NEEDS_LUX
def test_the_page_says_when_the_notes_are_not_settled(browser, tmp_path, width, height):
    pg, proc = page_for(browser, tmp_path, reply("unclear"), width, height)
    try:
        top = pg.inner_text(".fig.v2 .instrument")
        assert confirm.NOTES_NOT_SETTLED in top and "Read the notes on page" in top
    finally:
        pg.close()
        stop(proc)


@pytest.mark.parametrize("width,height", [(1366, 900), (390, 844)])
@pytest.mark.skipif(not (ROOT / "results" / "practice-ports").is_dir(),
                    reason="the saved reply that draws this pair's cable is not in this copy")
def test_a_condition_on_a_drawn_cable_comes_before_the_drawing_on_the_phone(browser, tmp_path, width, height):
    """No pair we hold has both a lettered note and a drawn cable on the local page, so the list gets one made up note
    (LOCAL_EXTRA_NOTE) and the notes reply names it: a check of the layout, through the real engine path."""
    pg, proc = page_for(browser, tmp_path, reply("limits", MADE_UP_NOTE["text"]), width, height, pair=DRAWN_PAIR,
                        extra_note=MADE_UP_NOTE)  # its first row is now the one that names the battery
    try:
        assert pg.query_selector(".answer-drawing") is not None and pg.query_selector(".connections") is not None
        top = pg.inner_text(".fig.v2 .instrument")
        assert "The maker's note b, page 10" in top and MADE_UP_NOTE["text"][:30] in top
        note, drawing = _top_of(pg, ".row-notes"), _top_of(pg, ".answer-drawing")
        assert note < drawing if width <= 760 else note is not None
    finally:
        pg.close()
        stop(proc)
