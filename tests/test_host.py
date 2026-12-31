"""The host program and the own manual way."""
from pathlib import Path

import pytest

from engine import docs, present

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"


def need(doc):
    try:
        if docs.doc_path(doc).exists():
            return
    except KeyError:
        pass
    pytest.skip(f"{doc}: the paper is not in git")


# A1. Settings with no value go: show a setting only when the paper prints its value.

@pytest.mark.parametrize("text", ["Closed Loop Protocol", "LV-BMS Baud Rate", "DIP Switch ADD", "Battery type (Menu 05)",
                                  "[24] BMS protocol Settings", "Dial Code Switch Settings", "Protocol RS485 or CAN",
                                  "Choose the correct battery brand/model", "Parallel DIP Switch", "ADD"])
def test_a_setting_with_no_value_is_not_shown(text):
    assert present._settings({"settings": [{"setting": text, "doc": None, "page": None}]}) == []


@pytest.mark.parametrize("text", ["Battery Setup: 0", "PCS port: CAN protocol (baud rate: 500kbps)",
                                  "Configure battery type to 'Lib' in LCD setting No. 08", "DIP switch #3 to ON",
                                  "LV-BMS Baud Rate: 500", "BMS comm. interface = CAN", "Program 03 -> Select 'Li-ion'",
                                  "DIP Switch #5 OFF, #6 ON (Goodwe protocol)", "CAN ADDRESS 00",
                                  "Inverter Dial Switch Code 4 (Solis)", "Curtail at SOC: 90%", "08 Lib"])
def test_a_setting_with_its_value_stays(text):
    assert [x["setting"] for x in present._settings({"settings": [{"setting": text, "doc": None, "page": None}]})] == [text]


# A2. One fact, one time: a pin already in the "leave empty" line of its side gets no second line.

def test_a_left_out_ground_pin_already_listed_is_not_said_twice(monkeypatch):
    port_a = {"doc": "x", "page": 15, "pins": {"1": "RS-485 B-", "4": "CAN Hi", "5": "CAN Lo", "6": "GND"}}
    port_b = {"doc": "y", "page": 14, "pins": {"4": "CANH", "5": "CANL", "6": "GND"}}
    cable = {"wires_answer": "map", "a_port": port_a, "b_port": port_b, "witness": {"a": "text", "b": "text"},
             "wires": [{"signal": "CAN_H", "a_pin": 4, "b_pin": 4}, {"signal": "CAN_L", "a_pin": 5, "b_pin": 5}],
             "left_out": [{"a_pin": 6, "b_pin": 6, "why": "this ground wire joins GND to GND; it is left out"}]}
    monkeypatch.setattr(present, "_witnessed", lambda c: True)
    monkeypatch.setattr(present, "pin_cut", lambda *a, **k: None, raising=False)
    monkeypatch.setattr(present, "print_cut", lambda *a, **k: None, raising=False)
    monkeypatch.setattr(present, "doc_title", lambda d: d)
    monkeypatch.setattr(present, "_printed", lambda port: port["pins"])
    pair = {"inverter": {"brand": "Sol-Ark", "model": "12K-2P-N"}, "battery": {"brand": "Pytes", "model": "E-BOX"}}
    lines = [x["why"] for x in present._cable_view(cable, pair)["leave_empty"]]
    inv = [w for w in lines if w.startswith("Inverter")]
    assert sum("6" in w for w in inv) == 1, lines
    assert sum(present.SAY_GROUND in w for w in lines) == 1, lines  # our rule, said once
    assert not any("it is left out" in w for w in lines)


# A3. A cut of a pin table shows all its rows (Discover HELIOS page 39 stopped at pin 7).

def test_the_discover_cut_holds_pin_8():
    need("discover-helios")
    import pymupdf
    box = present.cut_box("discover-helios", 39, [("CAN High", True), ("CAN Low", True), ("CAN Ground", False)])
    with pymupdf.open(docs.doc_path("discover-helios")) as d:
        eight = [pymupdf.Rect(ln["bbox"]) for b in d[38].get_text("dict")["blocks"] for ln in b.get("lines", [])
                 if "".join(s["text"] for s in ln["spans"]).strip() == "8"]
    assert eight and box.contains(eight[0])


# A4. "We hold no manual for Sungrow SH5.0RS" is no dead end: the held models of that side, each a tap.

def test_no_manual_lists_the_held_models_of_that_side():
    from tools import dev_server  # noqa: F401  (registers the manuals the app holds)
    cable = {"wires_answer": "papers_silent", "wires": None, "a_port": None, "b_port": None, "calls": [],
             "reason": "We hold no manual for Sungrow SH5.0RS.", "manuals": {"a": None, "b": "pylontech-us3000c-ul"}}
    pair = {"inverter": {"brand": "Sungrow", "model": "SH5.0RS"}, "battery": {"brand": "Pylontech", "model": "US3000C"}}
    v = present.cable_view(cable, pair)
    held = v["held"]
    assert held["side"] == "inverter"
    assert {"brand": "Victron Energy", "model": "MultiPlus-II 48/5000"} in held["models"]
    assert all(m["brand"] != "Pylontech" for m in held["models"])  # only the side we lack


def test_the_page_shows_the_held_models_as_taps():
    js = (APP / "app.js").read_text(encoding="utf-8")
    assert "v.held" in js and 'class="held"' in js


def test_a_circled_number_on_the_page_does_not_stop_the_cut():
    """'①' passes str.isdigit but is no pin number (seen on a real page while building the host, 28 Dec 2026)."""
    import pymupdf

    class Page:
        def get_text(self, kind):
            lines = [("①", (10, 10, 20, 20)), ("1", (10, 30, 20, 40)), ("2", (10, 50, 20, 60)), ("3", (10, 70, 20, 80))]
            return {"blocks": [{"lines": [{"bbox": b, "spans": [{"text": t}]} for t, b in lines]}]}

    box = present._whole_pin_column(Page(), pymupdf.Rect(0, 25, 100, 65))
    assert box.y1 >= 80


def test_a_saved_row_picture_needs_no_cutting_tool(tmp_path, monkeypatch):
    """The host has no tools/ folder: a row picture already cut on the PC must come back without importing it."""
    import sys
    from engine import rowview
    monkeypatch.setattr(rowview, "CUTS", tmp_path)
    (tmp_path / "row2-x.png").write_bytes(b"x")
    (tmp_path / "row2-x.json").write_text('{"letter_px": 20.9}', encoding="utf-8")
    monkeypatch.setitem(sys.modules, "tools.cut_rows", None)  # importing it now fails, as on the host
    assert rowview._cut("doc", 1, [], 1, [0], "row2-x") == ("/cuts/row2-x.png", 20.9)


def test_the_host_program_is_built_from_the_same_engine():
    """dist/host (tools/build_host.py) carries the engine as it is in the repo, and the page as it is."""
    import filecmp
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    src = root / "dist" / "host" / "src"
    if not src.exists():
        pytest.skip("no host build here (python tools/build_host.py)")
    eng = sorted(p.name for p in (root / "engine").glob("*.py"))
    same, diff, _ = filecmp.cmpfiles(root / "engine", src / "engine", eng, shallow=False)
    assert not diff and len(same) == len(eng)


def test_the_host_answers_the_app_rows_as_the_pc_does():
    """The host's own code (no PDF program) sends the same messages."""
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    if not (root / "dist" / "host" / "src" / "boot.py").exists() or not (root / "results" / "host" / "pc-messages.json").exists():
        pytest.skip("no host build here (python tools/build_host.py)")
    r = subprocess.run([sys.executable, str(root / "tools" / "host_local.py")], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert "differ: none" in r.stdout


def test_a_page_call_the_pc_never_made_is_refused_not_guessed():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "host"))
    import replay_pymupdf
    with pytest.raises(replay_pymupdf.NotPacked):
        doc = replay_pymupdf.open("not-recorded.pdf")
        len(doc)  # even its page count was never written down


def test_a_page_frame_around_a_table_is_not_a_second_table(monkeypatch):
    """pymupdf's table finder sometimes also gives the page's outer frame (Deye list 0133, page 2: 24,24,588,768
    around the real table) depending on what ran before in the process. The frame is not a table of the list."""
    from engine import table

    class T:
        def __init__(self, bbox):
            self.bbox = bbox

    class Page:
        rect = (0, 0, 612, 792)

        def get_text(self, kind):
            return []

        def find_tables(self):
            return type("F", (), {"tables": [T((24, 24, 588, 768)), T((51, 162, 554, 576))]})()

    class Doc:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def __iter__(self):
            return iter([Page()])

    monkeypatch.setattr(table.pymupdf, "open", lambda p: Doc())
    monkeypatch.setattr(table, "_grid", lambda t, words: ([], []))
    monkeypatch.setitem(table.docs.FILES, "frame-test", "x.pdf")
    assert [t["bbox"] for t in table.tables_of("frame-test")] == [(51, 162, 554, 576)]


def test_of_two_equal_pin_tables_the_cut_takes_the_first():
    """Victron GX page 96 prints CAN H and CAN L in three tables of one size. Float noise picked the second table on
    the PC and the third on the host (29 Dec 2026). Of boxes within 1 square pt, the first wins."""
    import pymupdf

    class Page:
        rect = pymupdf.Rect(0, 0, 600, 800)

        def search_for(self, t):
            y = {"CAN H": 0, "CAN L": 10}[t]
            return [pymupdf.Rect(76, 140 + y, 101.0, 148 + y), pymupdf.Rect(76, 400 + y, 101.0, 408 + y - 0.01)]

        def find_tables(self):
            return type("F", (), {"tables": []})()

        def get_text(self, kind):
            return {"blocks": []}

    box, _ = present._box(Page(), [("CAN H", True), ("CAN L", True)], False)
    assert box.y0 < 140


def test_discover_pin_6_is_named_even_when_the_reply_names_only_4_and_5():
    """"Battery pin 6: the paper prints CAN Ground" was gone (walk-free-6). The saved reply of row
    S1 names only pins 4 and 5; the empty pins come from the maker's own pin table, read by code."""
    import tempfile
    import time
    from engine import docs
    if not docs.doc_path("discover-helios").exists():
        pytest.skip("the papers are not on this PC")
    if not (ROOT / "results" / "cable-test").exists():
        pytest.skip("the saved model replies (they quote the makers' manuals) are not in the public copy")
    from host import flow
    from tools.build_host import setup_data
    s = setup_data()
    with tempfile.TemporaryDirectory() as t:
        srv = flow.make_server(flow.StubClient(s["REPLIES"]["S1"]), t + "/l.jsonl", time.time, s["LISTS_BY_MAKER"],
                               s["BYD_FAMILY"], judge_code=None, public_first_day=None, public_last_day=None,
                               per_visitor_per_hour=1000)
        last = flow.walk(srv, "v", s["ROWS"]["S1"]["pair"])
    leave = (last["answer"]["cable_view"] or {}).get("leave_empty") or []
    battery = [x for x in leave if x["side"] == "Battery"]
    assert battery and 6 in battery[0]["pins"] and "CAN Ground" in battery[0]["why"]
    assert not {4, 5} & set(battery[0]["pins"])
