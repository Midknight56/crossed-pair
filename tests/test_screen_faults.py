"""The five small faults on the answer screens V2 (25 Dec 2026).
Taken up again on 28 Dec 2026, on a branch from first-screen."""
import json
from pathlib import Path

import pytest

from engine import present

APP = Path(__file__).resolve().parent.parent / "app"
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def cables_shown(monkeypatch):
    monkeypatch.setattr(present, "CABLES_SHOWN", True)


PAIR = {"inverter": {"brand": "Victron Energy", "model": "Cerbo GX"},
        "battery": {"brand": "Pylontech", "model": "US3000C"}}
VICTRON = {"doc": "inv", "page": 94, "name": "VE.Can", "pins": {1: "NC", 2: "NC", 3: "NET-C (V-)", 4: "NC", 5: "NC",
                                                                6: "NET-S (V+)", 7: "CAN-H", 8: "CAN-L"}}
PYLON = {"doc": "bat", "page": 19, "name": "CAN", "pins": {4: "CANH", 5: "CANL", 6: "CAN GND", 7: "NA", 8: "NA"}}
MAP = {"wires_answer": "map", "a_port": VICTRON, "b_port": PYLON,
       "wires": [{"signal": "CANH", "a_pin": 7, "b_pin": 4}, {"signal": "CANL", "a_pin": 8, "b_pin": 5}],
       "must_not": [{"side": "a", "pins": [3, 6], "why": "Connecting them may cause damage", "doc": "inv", "page": 94}],
       "left_out": [], "settings": [], "witness": {"a": "text", "b": "text"}}  # both sides passed the second reader


def stub(monkeypatch):
    monkeypatch.setattr(present, "pin_cut", lambda doc, page, labels, every_hit=False:
                        f"/cuts/{doc}-{page}{'-every' if every_hit else ''}.png")
    monkeypatch.setattr(present, "_printed", lambda port: port["pins"])
    monkeypatch.setattr(present, "doc_title", lambda doc: f"{doc} manual")


# 1. The maker's row: 6 px of air, and the two pieces on the computer too when letters would be under 11 px.

def test_the_row_cut_keeps_air_under_the_letters_and_says_how_tall_they_are(tmp_path, monkeypatch):
    import fitz
    from tools import cut_rows
    pdf = tmp_path / "list.pdf"
    d = fitz.open()
    pg = d.new_page(width=400, height=200)
    for y, text in ((40, "Inverter   Battery"), (60, "SPF 5000 ES   US3000C")):
        pg.insert_text((20, y), text, fontsize=9)
    d.save(pdf)
    table = {"page": 1, "spans": [(15, 200), (200, 380)],
             "rows": [{"y0": 30, "y1": 43, "cells": ["Inverter", "Battery"]},
                      {"y0": 50, "y1": 63, "cells": ["SPF 5000 ES", "US3000C"]}]}
    monkeypatch.setattr(cut_rows.table, "tables_of", lambda doc: [table])
    monkeypatch.setitem(cut_rows.docs.FILES, "list", str(pdf))
    out = cut_rows.cut_row("list", 1, [0], 1, [0, 1], tmp_path / "row.png")
    from PIL import Image
    im = Image.open(tmp_path / "row.png").convert("L")
    air = cut_rows.AIR
    assert air >= round(6 * cut_rows.DPI / 96)
    bottom = [im.getpixel((x, y)) for y in range(im.height - air, im.height) for x in range(im.width)]
    assert min(bottom) > 240  # nothing dark in the air under the row
    assert 8 < out["letter_px"] < 40  # 9 pt letters at 220 dpi: about 19 px with their box, about 13 px cap height


def test_the_page_shows_the_two_pieces_on_a_computer_when_letters_would_be_under_11_px():
    js = (APP / "app.js").read_text(encoding="utf-8")
    assert "letter_px" in js and "split" in js and "< 11" in js
    css = (APP / "app.css").read_text(encoding="utf-8")
    assert ".bigrow.split img.whole" in css and ".bigrow.split img.part" in css


# 2. "cables manual manual".

def test_no_manual_title_says_manual_twice():
    meta = json.loads((ROOT / "data" / "manuals.json").read_text(encoding="utf-8"))
    for doc, m in meta.items():
        if isinstance(m, dict):
            t = present.doc_title(doc).lower().split()
            assert not any(a == b for a, b in zip(t, t[1:])), present.doc_title(doc)


# 3. A typed table may not say that the paper prints it.

def test_a_paper_with_no_picture_says_it_is_typed_from_the_page(monkeypatch):
    stub(monkeypatch)
    monkeypatch.setattr(present, "pin_cut", lambda doc, page, labels, every_hit=False: None)
    monkeypatch.setattr(present, "print_cut", lambda doc, labels: None)
    v = present.cable_view(MAP, PAIR)
    assert v["papers"][0]["title"] == "Inverter: typed from its page"


def test_a_web_page_with_a_printed_copy_shows_a_real_cut_of_the_copy(monkeypatch):
    stub(monkeypatch)
    monkeypatch.setattr(present, "pin_cut", lambda doc, page, labels, every_hit=False:
                        None if doc == "inv" else "/cuts/x.png")
    monkeypatch.setattr(present, "print_cut", lambda doc, labels: ("/cuts/print.png", 2) if doc == "inv" else None)
    v = present.cable_view(MAP, PAIR)
    p = v["papers"][0]
    assert p["title"] == "Inverter: what its paper prints" and p["picture"] == "/cuts/print.png"
    assert "printed copy" in p["source"] and "page 2" in p["source"]


def test_the_victron_cable_page_has_its_printed_copy_named():
    assert present.PRINTED_COPY["victron-ve-can-bms-cable"].endswith("victron_vecan_bms_cables_cable-page.pdf")


# 4. "Leave these pins empty" is made by code from the pin tables, never from the AI's sentences.

def test_leave_these_pins_empty_comes_from_the_pin_table(monkeypatch):
    stub(monkeypatch)
    v = present.cable_view(MAP, PAIR)
    whys = [e["why"] for e in v["leave_empty"]]
    assert "Inverter pins 1, 2, 4, 5: the paper prints NC. Pin 3: NET-C (V-). Pin 6: NET-S (V+)." in whys
    assert "Battery pin 6: the paper prints CAN GND. Pins 7, 8: NA. " + present.SAY_GROUND in whys  # our rule
    assert not any("damage" in w for w in whys)


def test_a_view_with_no_wire_lists_no_pins_to_leave_empty(monkeypatch):
    stub(monkeypatch)
    silent = dict(MAP, wires_answer="papers_silent", wires=None)
    assert present.cable_view(silent, PAIR)["leave_empty"] == []


# 5. Two layouts in one paper: the cut of the paper stands above the buttons.

def test_two_layouts_show_the_cut_of_the_paper_above_the_buttons(monkeypatch):
    stub(monkeypatch)
    monkeypatch.setattr(present, "wires_for_port", lambda cable, name: dict(MAP))
    choose = {"wires_answer": "choose_port", "b_port": PYLON, "a_port": None,
              "port_choice": {"side": "a", "ports": [
                  {"name": "BMS (green label)", "doc": "lux", "page": 7, "use": "", "can_h": 4, "can_l": 5},
                  {"name": "BMS (blue label)", "doc": "lux", "page": 7, "use": "", "can_h": 1, "can_l": 2}]},
              "ports": {"a": [], "b": [PYLON]}, "witness": {"a": "text", "b": "text"}}
    v = present.cable_view(choose, PAIR)
    # every copy of the labels: both layouts in the cut; "cuts", not "papers" (the left column draws papers)
    assert v["cuts"] == [{"picture": "/cuts/lux-7-every.png", "source": "lux manual, page 7"}]
    assert "papers" not in v
    js = (APP / "app.js").read_text(encoding="utf-8")
    i = js.index('v.kind === "choose_port"')
    assert "v.cuts" in js[i:i + 900]
