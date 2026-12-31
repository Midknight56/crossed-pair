"""The first screen, "two cables side by side"."""
import json
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def tags():
    p = Tags()
    p.feed((APP / "index.html").read_text(encoding="utf-8"))
    return p.tags


def test_the_tab_order_is_brand_model_brand_model_button_examples():
    order = [a.get("id") for t, a in tags() if t in ("input", "button") and a.get("id")]
    assert order[:7] == ["ib", "im", "bb", "bm", "go", "ex1", "ex2"]


def test_every_field_has_a_label():
    labels = {a["for"] for t, a in tags() if t == "label" and "for" in a}
    for t, a in tags():
        if t == "input":
            assert a["id"] in labels


def test_the_two_cards_come_before_the_form_and_draw_from_data():
    # the look of 29 Dec 2026: shop cable, then the cable from the manuals
    html = (APP / "index.html").read_text(encoding="utf-8")
    assert html.index("Shop cable") < html.index("From the manuals") < html.index('id="ask"')
    assert "Wrong pins" in html and "Pins match" in html
    js = (APP / "first.js").read_text(encoding="utf-8")
    assert "cableSVG" in js and "{ a: 7, b: 4 }, { a: 8, b: 5 }" in js and '7: "CAN-H"' in js and '4: "CAN-H"' in js


def test_the_fonts_ship_with_the_app_and_nothing_loads_from_another_server():
    for f in ("selawk.woff2", "selawkb.woff2", "CascadiaMono.woff2", "archivo-800-900.woff2",
              "LICENSE-selawik.txt", "LICENSE-cascadia.txt", "LICENSE-archivo.txt"):
        assert (APP / "fonts" / f).exists(), f
    for f in APP.glob("*.*"):
        if f.suffix in (".html", ".css", ".js"):
            assert not re.search(r"(?:src|href|url)\s*[=(]\s*[\"']?https?://", f.read_text(encoding="utf-8")), f.name
    css = (APP / "look.css").read_text(encoding="utf-8")
    assert "fonts/selawk.woff2" in css and "fonts/CascadiaMono.woff2" in css and "fonts/archivo-800-900.woff2" in css


def test_the_finished_examples_are_saved_answers_that_are_right():
    one = json.loads((APP / "examples" / "victron-deye.json").read_text(encoding="utf-8"))
    cv = one["answer"]["cable_view"]
    assert one["state"] == "answer" and cv["kind"] == "map"
    assert [(w["a"], w["b"]) for w in cv["wires"]] == [(7, 4), (8, 5)]  # the real answer of version 5 (tools/save_example.py)
    two = json.loads((APP / "examples" / "felicity-deye.json").read_text(encoding="utf-8"))
    assert two["answer"]["cable_view"]["kind"] == "silent" and two["answer"]["cable_view"]["ask_maker"]


# the screen must also work while no cable may be shown (no secret run has passed both marks).

def test_one_switch_says_if_cables_are_shown_and_the_page_reads_the_same():
    from engine import present
    cfg = json.loads((APP / "config.json").read_text(encoding="utf-8"))
    assert cfg["cables_shown"] is present.CABLES_SHOWN  # True since version 5 passed (tests/test_show_cables.py)


def test_a_held_cable_view_has_no_wire_and_no_pin_mark(monkeypatch):
    from engine import present
    from engine import docs
    for d in ("victron-gx-manual", "deye-se-g5.1-pro-b"):  # the makers' papers are not in git
        if not (docs.RAW / docs.FILES[d]).exists():
            pytest.skip(f"the maker's paper {d} is not in data/raw; fetch it with: python tools/fetch_papers.py")
    monkeypatch.setattr(present, "CABLES_SHOWN", False)
    port_a = {"doc": "victron-gx-manual", "page": 94, "name": "VE.Can", "pins": {"7": "CAN-H", "8": "CAN-L"}}
    port_b = {"doc": "deye-se-g5.1-pro-b", "page": 10, "name": "PCS", "pins": {"4": "CANH", "5": "CANL"}}
    cable = {"wires_answer": "map", "a_port": port_a, "b_port": port_b, "manuals": {"a": port_a["doc"], "b": port_b["doc"]},
             "witness": {"a": "text", "b": "text"},
             "wires": [{"signal": "CANH", "a_pin": 7, "b_pin": 4}, {"signal": "CANL", "a_pin": 8, "b_pin": 5}]}
    pair = {"inverter": {"brand": "Victron Energy", "model": "Cerbo GX"}, "battery": {"brand": "Deye", "model": "SE-G5.1 Pro-B"}}
    v = present.cable_view(cable, pair)
    assert v["kind"] == "held" and v["text"] == present.HELD_TEXT
    assert [(p["doc"], p["page"]) for p in v["pages"]] == [("victron-gx-manual", 94), ("deye-se-g5.1-pro-b", 10)]
    assert "wires" not in json.dumps(v) and "a_pin" not in json.dumps(v)
    held = present.held_answer({"verdict": "no_list", "cable": cable, "cable_view": v})
    assert "a_pin" not in json.dumps(held) and held["cable"]["wires_answer"] == "held"


def test_a_view_with_no_wire_is_not_held(monkeypatch):
    from engine import present
    monkeypatch.setattr(present, "CABLES_SHOWN", False)
    assert present.hold({"kind": "silent", "wires": []})["kind"] == "silent"
    assert present.hold({"kind": "no_manual", "text": "x"})["kind"] == "no_manual"


def test_every_example_has_a_held_copy_with_no_wire():
    for name in ("victron-deye", "felicity-deye"):
        held = json.loads((APP / "examples" / f"{name}.held.json").read_text(encoding="utf-8"))
        assert held["answer"]["cable_view"]["kind"] in ("held", "silent")
        assert "a_pin" not in json.dumps(held) and '"wires": [{' not in json.dumps(held)


def test_the_page_draws_the_held_state_and_the_short_safety_line():
    js = (APP / "app.js").read_text(encoding="utf-8")
    assert '"held"' in js and "config.json" in js and ".held.json" in js
    assert "Switch both boxes off" not in js + (APP / "index.html").read_text(encoding="utf-8")


def test_change_brings_back_the_first_screen():
    js = (APP / "app.js").read_text(encoding="utf-8")
    assert "showFirst" in js


def test_example_two_shows_no_pin_name_the_deye_paper_does_not_print():
    for f in ("felicity-deye.json", "felicity-deye.held.json"):
        v = json.loads((APP / "examples" / f).read_text(encoding="utf-8"))["answer"]["cable_view"]
        assert "6" not in v["b"]["pins"], f
