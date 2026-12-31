"""A port with no wire drawn, whose named page has text but none of this
port's CAN labels, shows the file page of the same paper that prints that number at its head or foot and holds the CAN
labels. Exactly one such page: that page, everywhere on the answer. None or more: no picture and no page number, only
the paper's name. A scan stays as it is. The pins and the kind of answer never change.
the plug names each pin whose label our rule reads as CAN-H or CAN-L ("BAT CAN H" shows CAN-H)."""
import itertools

import pymupdf
import pytest

from engine import docs, present

FILL = ("This part of the manual tells the installer how to make the cable and where each connector goes on the "
        "lower side of the box before the first start")
N = itertools.count()
PAIR = {"inverter": {"brand": "B", "model": "I"}, "battery": {"brand": "B", "model": "T"}}
PINS = {"1": "BAT 485 B", "2": "BAT 485 A", "3": "BAT CAN L", "4": "BAT CAN H", "5": "NC", "8": "GND-S"}


def make(tmp_path, monkeypatch, battery_pages=(1,), scan=False):
    d = pymupdf.open()
    for k in range(1, 11):
        pg = d.new_page(width=595, height=842)
        if k in battery_pages:
            pg.insert_text((40, 820), "09")
            pg.insert_text((40, 60), "Battery Communication Connection", fontsize=14)
            pg.insert_text((40, 90), FILL, fontsize=6)
            for i, (n, lab) in enumerate(PINS.items()):
                pg.insert_text((60, 130 + 14 * i), f"{n}  {lab}", fontsize=9)
        elif k == 9:
            pg.insert_text((40, 820), "13")
            if not scan:
                pg.insert_text((40, 60), "Meter and CT Connection", fontsize=14)
                pg.insert_text((40, 90), FILL, fontsize=6)
                pg.insert_text((60, 130), "1 Meter RS485-B  2 Meter RS485-A  5 CT1 N  6 CT1 P  8 CT2 P", fontsize=9)
        else:
            pg.insert_text((40, 820), str(k + 2))
            pg.insert_text((40, 90), FILL, fontsize=6)
    doc = f"t-lux-{next(N)}"
    f = tmp_path / f"{doc}.pdf"
    d.save(f)
    monkeypatch.setitem(docs.FILES, doc, str(f))
    monkeypatch.setattr(present, "CUTS", tmp_path / "cuts")
    return doc


def bat(doc="t-bat"):
    return {"doc": doc, "page": 19, "name": "Link Port", "pins": {"4": "CAN-H", "5": "CAN-L", "6": "CAN-GND"}}


@pytest.fixture(autouse=True)
def battery_paper(tmp_path, monkeypatch):
    d = pymupdf.open()
    for k in range(1, 20):
        pg = d.new_page(width=595, height=842)
        pg.insert_text((40, 90), FILL, fontsize=6)
        if k == 19:
            pg.insert_text((60, 130), "Pin4 CAN-H  Pin5 CAN-L  Pin6 CAN-GND", fontsize=9)
    f = tmp_path / "bat.pdf"
    d.save(f)
    monkeypatch.setitem(docs.FILES, "t-bat", str(f))


def silent(doc, page=9):
    return {"wires_answer": "papers_silent", "wires": None, "manuals": {"a": doc, "b": "t-bat"},
            "a_port": {"doc": doc, "page": page, "name": "Battery Communication", "pins": dict(PINS)}, "b_port": bat()}


def test_the_page_that_prints_the_number_and_the_labels_is_shown(tmp_path, monkeypatch):
    doc = make(tmp_path, monkeypatch)
    v = present.cable_view(silent(doc), PAIR)
    assert v["kind"] == "silent" and v["a"]["page"] == 1
    assert v["papers"][0]["source"].endswith("page 1") and v["papers"][0]["picture"]
    assert v["a"]["pins"]["4"] == "CAN-H" and v["a"]["pins"]["3"] == "CAN-L"


def test_two_such_pages_show_no_page(tmp_path, monkeypatch):
    doc = make(tmp_path, monkeypatch, battery_pages=(1, 2))
    v = present.cable_view(silent(doc), PAIR)
    assert v["a"]["page"] is None
    assert v["papers"][0]["picture"] is None and "page" not in v["papers"][0]["source"]
    assert v["a"]["pins"]["4"] == "CAN-H"  #: the paper prints it, on a page we do not name


def test_a_scan_stays_as_it_is(tmp_path, monkeypatch):
    doc = make(tmp_path, monkeypatch, scan=True)
    assert present.cable_view(silent(doc), PAIR)["a"]["page"] == 9


def test_a_drawn_cable_keeps_its_page(tmp_path, monkeypatch):
    doc = make(tmp_path, monkeypatch)
    cable = dict(silent(doc), wires_answer="map", witness={"a": "text", "b": "text"},
                 wires=[{"signal": "CANH", "a_pin": 4, "b_pin": 4}, {"signal": "CANL", "a_pin": 3, "b_pin": 5}])
    monkeypatch.setattr(present, "_witnessed", lambda c: True)
    v = present.cable_view(cable, PAIR)
    assert v["kind"] == "map" and v["a"]["page"] == 9


def test_read_it_here_shows_the_true_page_too(tmp_path, monkeypatch):
    doc = make(tmp_path, monkeypatch)
    monkeypatch.setattr(present, "_can_labels", lambda d, p: [("CAN", True)])  # page 9 passes the no-table check
    cable = dict(silent(doc), wires_answer="unsure",
                 unsure={"side": "a", "doc": doc, "page": 9, "port": "Battery Communication", "how": "print",
                         "text": "Read it here:"})
    v = present.cable_view(cable, PAIR)
    assert v["kind"] == "unsure" and v["page"] == 1 and v["source"].endswith("page 1")


def test_a_page_read_from_its_picture_keeps_its_page(tmp_path, monkeypatch):
    doc = make(tmp_path, monkeypatch)
    cable = dict(silent(doc), wires_answer="unsure",
                 unsure={"side": "a", "doc": doc, "page": 9, "port": "Battery Communication", "how": "ocr",
                         "text": "Read it here:"})
    assert present.cable_view(cable, PAIR)["page"] == 9


def test_the_plug_names_every_can_pin_by_our_rule(tmp_path, monkeypatch):
    """A pin whose label our rule reads as CAN-H or CAN-L is named on the plug, even when the page's words
    do not give the label back (a picture table, an odd spelling)."""
    doc = make(tmp_path, monkeypatch)
    monkeypatch.setattr(present, "_printed", lambda port: {})
    v = present.cable_view(silent(doc, page=1), PAIR)
    assert v["a"]["pins"] == {"3": "CAN-L", "4": "CAN-H"}
    assert v["b"]["pins"] == {"4": "CAN-H", "5": "CAN-L"}
