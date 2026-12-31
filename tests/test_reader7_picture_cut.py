"""The picture beside a pin list shows the pin
table of that port. Version 6 showed "Dry contact" from the top of the page: with no wire drawn no label was used, the
cut took the whole page, and its side file did not say "whole", so the card cropped the page's middle."""
import pymupdf
import pytest

from engine import docs, present


@pytest.fixture
def paper(tmp_path, monkeypatch):
    d = pymupdf.open()
    pg = d.new_page(width=595, height=842)
    pg.insert_text((60, 100), "6.1 Dry contact", fontsize=18)
    pg.insert_text((60, 130), "1. RSD power supply  2. Temperature sampling", fontsize=9)
    pg.insert_text((60, 600), "6.2 RS485/CAN communication port", fontsize=16)
    for k, (n, lab) in enumerate([(1, "RS485-B"), (2, "RS485-A"), (3, "Gnd"), (4, "CANH"), (5, "CANL"), (6, "Gnd")]):
        pg.insert_text((120, 640 + 16 * k), f"Pin {n}", fontsize=9)
        pg.insert_text((260, 640 + 16 * k), lab, fontsize=9)
    f = tmp_path / "paper.pdf"
    d.save(f)
    monkeypatch.setitem(docs.FILES, "t-paper", str(f))
    monkeypatch.setattr(present, "CUTS", tmp_path / "cuts")
    return "t-paper"


PINS = {1: "RS485-B", 2: "RS485-A", 3: "Gnd", 4: "CANH", 5: "CANL", 6: "Gnd"}


def test_with_no_wire_the_cut_still_finds_the_port_table(paper):
    p = present._paper({"doc": paper, "page": 1, "name": "RS485/CAN", "pins": PINS}, "a", set())
    assert "whole" not in p
    info = present.cut_info(p["picture"])
    assert info["width_pt"] < 595 and not info.get("whole")


def test_a_whole_page_cut_says_whole(paper):
    p = present._paper({"doc": paper, "page": 1, "name": "RS485", "pins": {1: "RS485-B1", 2: "NC(empty)"}}, "b", set())
    assert p["whole"] is True
