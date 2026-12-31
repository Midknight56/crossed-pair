"""one app from show-cables and screen-faults, and six repairs."""
import json
from pathlib import Path

import pytest

from engine import docs, present

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
PAIR = {"inverter": {"brand": "Victron Energy", "model": "MultiPlus-II 48/5000"},
        "battery": {"brand": "Deye", "model": "SE-G5.1 Pro-B"}}


def need(*ids):
    for i in ids:
        if not (docs.RAW / docs.FILES[i]).exists():
            pytest.skip(f"the maker's paper {i} is not in data/raw; fetch it with: python tools/fetch_papers.py")


def example(name):
    return json.loads((APP / "examples" / f"{name}.json").read_text(encoding="utf-8"))


# 1. Example 1: MultiPlus-II with Deye, a real read of version 5, and where the cable goes in.

def test_example_one_is_the_multiplus_with_deye_from_a_real_read():
    ex = example("victron-deye")
    assert ex["ask"]["inverter"]["model"] == "MultiPlus-II 48/5000"
    assert ex["answer"]["verdict"] != "no_list"  # Deye's list names Victron's inverters
    cv = ex["answer"]["cable_view"]
    assert cv["kind"] == "map" and [(w["a"], w["b"]) for w in cv["wires"]] == [(7, 4), (8, 5)]
    assert set(ex["answer"]["cable"]["witness"]) == {"a", "b"}
    path = ROOT / "results" / "examples" / "victron-deye-cable.json"
    if not path.exists():
        pytest.skip("the saved model replies (they quote the makers' manuals) are not in the public copy")
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["pair"]["inverter"]["model"] == "MultiPlus-II 48/5000" and saved["dollars"] <= 0.05


def test_example_one_says_the_cable_goes_into_the_gx_box_with_its_page():
    g = example("victron-deye")["answer"]["cable_view"]["goes_into"]
    assert g["text"] == "This cable goes into the Victron GX device (its VE.Can or BMS-Can port), not into the MultiPlus-II 48/5000 itself."
    assert g["source"].endswith("web page (page 1 of our printed copy)")
    assert "v.goes_into" in (APP / "app.js").read_text(encoding="utf-8")


def test_the_page_named_for_the_gx_box_prints_it():
    import pymupdf
    path = docs.RAW / present.PRINTED_COPY["victron-ve-can-bms-cable"]
    if not path.exists():
        pytest.skip("Victron's printed cable page is not in data/raw; fetch it with: python tools/fetch_papers.py")
    page, says = present.GOES_INTO["victron-ve-can-bms-cable"]["page"], present.GOES_INTO["victron-ve-can-bms-cable"]["says"]
    with pymupdf.open(path) as d:
        assert says in " ".join(d[page - 1].get_text().split())


# 2. Every cut shows the full width of its table: no printed line is cut at the side.

@pytest.mark.parametrize("doc,page,labels", [("victron-gx-manual", 94, ["CAN-H", "CAN-L"]),
                                              ("deye-se-g5.1-pro-b", 10, ["CANH", "CANL"])])
def test_a_cut_cuts_no_printed_line_at_its_side(doc, page, labels):
    need(doc)
    import pymupdf
    box = present.cut_box(doc, page, [(t, True) for t in labels])
    with pymupdf.open(docs.doc_path(doc)) as d:
        for blk in d[page - 1].get_text("dict")["blocks"]:
            for line in blk.get("lines", []):
                r = pymupdf.Rect(line["bbox"])
                mid = (r.y0 + r.y1) / 2
                if box.y0 < mid < box.y1 and r.x1 > box.x0 and r.x0 < box.x1:
                    text = "".join(s["text"] for s in line["spans"]).strip()
                    assert r.x0 >= box.x0 - 1 and r.x1 <= box.x1 + 1, (text, r, box)


# 3. Two pin names in the drawing stand 6 px apart or more (measured on screen by tools/shoot_cables.py).

def test_the_screen_check_measures_each_pin_name_against_all_text():
    # 3 px, against ALL text on the page (the moved CAN-L lay on "Battery · PCS Port")
    if not (ROOT / "tools" / "shoot_cables.py").exists():
        pytest.skip("tools/shoot_cables.py (screens with the makers' page cuts) is not in the public copy")
    src = (ROOT / "tools" / "shoot_cables.py").read_text(encoding="utf-8")
    assert "NAME_GAP = 3" in src and "createTreeWalker" in src and "lacks CAN-H or CAN-L" in src


def test_can_names_always_stay_on_the_name_line():
    js = (APP / "plug.js").read_text(encoding="utf-8") + (APP / "app.js").read_text(encoding="utf-8")
    assert "dropName" in js and 'data-can' in js and 'dataset.can === "1"' in js
    assert "1.25" not in js and 'setAttribute("y"' not in js  # no name moves to a second line


# 4. Every page number on screen is the page that prints that fact.

def test_every_page_of_example_one_is_the_page_of_its_pin_table():
    cv = example("victron-deye")["answer"]["cable_view"]
    assert cv["a"]["page"] == 2 and cv["b"]["page"] == 10  # Victron's table: printed copy page 2; Deye: page 10
    for e in cv["leave_empty"]:
        assert e["page"] == (2 if e["side"] == "Inverter" else 10), e
    assert "page 2" in cv["papers"][0]["source"] and "page 10" in cv["papers"][1]["source"]
    assert "p. 88" not in json.dumps(cv) and "page 88" not in json.dumps(cv)


# 5 and 6. "Unsure": the pin table cut readable on a phone, the whole page one tap away, plain words.

UNSURE = {"wires_answer": "unsure", "unsure": {"side": "a", "doc": "growatt-spf-3500-5000-es", "page": 8, "port": "BMS",
                                               "text": "Our reader says these papers print no pin table, but our text reader finds CAN-H and CAN-L here. Read it here:",
                                               "how": "text", "ours": {"CANH": 4, "CANL": 5}}}


def test_unsure_says_it_in_plain_words(monkeypatch):
    monkeypatch.setattr(present, "pin_cut", lambda doc, page, labels, every_hit=False: f"/cuts/{doc}-{page}-{len(labels)}.png")
    v = present.cable_view(UNSURE, PAIR)
    assert v["text"] == "We are not sure about these pins. Read this table yourself:"
    assert present.SAY_NO_SECOND == v["text"]
    for f in ("app.js", "index.html"):
        text = (APP / f).read_text(encoding="utf-8").lower()
        assert "our reader" not in text and "text reader" not in text
    assert "reader" not in json.dumps(v).lower()


def test_unsure_cuts_the_pin_table_and_keeps_the_whole_page_one_tap_away(monkeypatch):
    need("growatt-spf-3500-5000-es")  # the CAN words are found on the maker's page
    monkeypatch.setattr(present, "pin_cut", lambda doc, page, labels, every_hit=False: f"/cuts/{doc}-{page}-{len(labels)}.png")
    v = present.cable_view(UNSURE, PAIR)
    assert v["page_picture"] == "/cuts/growatt-spf-3500-5000-es-8-0.png"  # no label: the whole page
    assert v["picture"] != v["page_picture"]  # the cut has the CAN labels it looks for
    js = (APP / "app.js").read_text(encoding="utf-8")
    assert "v.page_picture" in js and "The whole page" in js


def test_the_unsure_cut_is_readable_at_390_px():
    need("growatt-spf-3500-5000-es")
    v = present.cable_view(UNSURE, PAIR)
    info = present.cut_info(v["picture"])
    shown = 390 - 2 * 28  # the phone card's inner width (tools/shoot_cables.py measures the real one)
    assert info["letter_pt"] * shown / info["width_pt"] >= 9, info


# Deye's "baud rate: 500kbps" showed page 10; the manual prints it on page 9.

def test_a_setting_shows_the_page_that_prints_it(monkeypatch):
    texts = {9: "PCS: inverter communication terminal (RJ45 port) follow the CAN protocol (baud rate: 500kbps), and RS-485",
             10: "(1) PCS Port definition 1 485-B 2 485-A 4 CANH 5 CANL"}
    monkeypatch.setattr(docs, "search_texts", lambda doc: texts)
    cable = {"settings": [{"box": "battery", "setting": "PCS port: CAN protocol (baud rate: 500kbps)", "doc": "deye-x",
                           "page": 10, "for_this_pair": False, "note": "It does not name this inverter."}]}
    s = present._settings(cable)[0]
    assert s["source"].endswith("page 9"), s
    texts[9] = "nothing here"
    s = present._settings(cable)[0]
    assert "page" not in s["source"], s  # no page prints it: no page number on screen


def test_example_one_names_page_9_for_the_baud_rate():
    sets = json.loads((APP / "examples" / "victron-deye.json").read_text(encoding="utf-8"))["answer"]["cable_view"]["settings"]
    baud = [x for x in json.dumps(sets).split('"') if "500kbps" in x]
    assert baud and "page 9" in json.dumps(sets) and "page 10)" not in json.dumps(sets)
