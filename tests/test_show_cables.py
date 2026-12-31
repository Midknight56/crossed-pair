"""version 5 passed its secret test, so the cable is shown, but only
when each side passed its second reader, with both pages beside it and a line that says to check them."""
import json
from pathlib import Path

from engine import present

APP = Path(__file__).resolve().parents[1] / "app"
A = {"doc": "inv", "page": 3, "name": "BMS", "pins": {"7": "CAN-H", "8": "CAN-L"}}
B = {"doc": "bat", "page": 9, "name": "PCS", "pins": {"4": "CANH", "5": "CANL"}}
PAIR = {"inverter": {"brand": "I", "model": "X"}, "battery": {"brand": "B", "model": "Y"}}


def a_map(witness):
    out = {"wires_answer": "map", "a_port": dict(A), "b_port": dict(B), "manuals": {"a": "inv", "b": "bat"},
           "wires": [{"signal": "CANH", "a_pin": 7, "b_pin": 4}, {"signal": "CANL", "a_pin": 8, "b_pin": 5}]}
    if witness is not None:
        out["witness"] = witness
    return out


def stubs(monkeypatch):
    monkeypatch.setattr(present, "pin_cut", lambda doc, page, labels, every_hit=False: f"/cuts/{doc}-{page}.png")
    monkeypatch.setattr(present, "print_cut", lambda doc, labels: None, raising=False)  # on branch screen-faults
    monkeypatch.setattr(present, "_printed", lambda port: port["pins"])
    monkeypatch.setattr(present, "doc_title", lambda doc: f"{doc} manual")


def test_the_cable_is_switched_on_in_the_engine_and_the_page():
    assert present.CABLES_SHOWN is True
    assert json.loads((APP / "config.json").read_text(encoding="utf-8"))["cables_shown"] is True


def test_a_cable_with_a_second_reader_on_each_side_is_drawn(monkeypatch):
    stubs(monkeypatch)
    v = present.cable_view(a_map({"a": "text", "b": "second_ai"}), PAIR)
    assert v["kind"] == "map" and [(w["a"], w["b"]) for w in v["wires"]] == [(7, 4), (8, 5)]


def test_no_cable_is_drawn_without_a_second_reader_for_each_side(monkeypatch):
    stubs(monkeypatch)
    for witness in (None, {}, {"a": "text"}, {"b": "second_ai"}):
        v = present.cable_view(a_map(witness), PAIR)
        assert v["kind"] == "unsure", witness
        assert "wires" not in v and "7" not in json.dumps(v.get("pins", {})), witness


def test_a_port_choice_needs_a_second_reader_too(monkeypatch):
    stubs(monkeypatch)
    p1 = {"doc": "bat", "page": 9, "name": "CAN A", "pins": {"4": "CANH", "5": "CANL"}}
    p2 = {"doc": "bat", "page": 9, "name": "CAN B", "pins": {"1": "CANH", "2": "CANL"}}
    cable = {"wires_answer": "choose_port", "a_port": dict(A), "b_port": None, "manuals": {"a": "inv", "b": "bat"},
             "ports": {"b": [p1, p2]},
             "port_choice": {"side": "b", "ports": [dict(p1, can_h=4, can_l=5), dict(p2, can_h=1, can_l=2)]}}
    assert present.cable_view(cable, PAIR)["kind"] == "unsure"
    cable["witness"] = {"a": "text", "b": "text"}
    assert present.cable_view(cable, PAIR)["kind"] == "choose_port"


def test_unsure_and_silent_stay_as_they_are(monkeypatch):
    stubs(monkeypatch)
    unsure = {"wires_answer": "unsure", "unsure": {"side": "b", "doc": "bat", "page": 9, "text": "Read it here:"}}
    v = present.cable_view(unsure, PAIR)
    assert v["kind"] == "unsure" and v["text"] == present.SAY_UNSURE  # plain words
    silent = {"wires_answer": "papers_silent", "reason": "The papers print no CAN pins.", "manuals": {"a": "inv", "b": "bat"}}
    assert present.cable_view(silent, PAIR)["kind"] != "map"


def test_the_cable_says_to_check_the_pins_against_both_pages(monkeypatch):
    stubs(monkeypatch)
    v = present.cable_view(a_map({"a": "text", "b": "text"}), PAIR)
    assert [p["picture"] for p in v["papers"]] == ["/cuts/inv-3.png", "/cuts/bat-9.png"]
    assert v["check"] == "Check these pins against the two makers' pages before the plug goes in."
    js = (APP / "app.js").read_text(encoding="utf-8")
    assert "v.check" in js


def test_no_words_promise_the_answer_is_always_right():
    for f in ("index.html", "app.js", "first.js"):
        text = (APP / f).read_text(encoding="utf-8").lower()
        for word in ("always right", "guaranteed", "100%", "never wrong", "certified"):
            assert word not in text, (f, word)
    assert not any(w in present.SAY_CHECK.lower() for w in ("always", "sure", "guarantee"))


def test_the_first_example_is_victron_and_deye_with_the_same_pins_as_the_card():
    html = (APP / "index.html").read_text(encoding="utf-8")
    assert 'id="ex1" data-example="victron-deye"' in html
    ex = json.loads((APP / "examples" / "victron-deye.json").read_text(encoding="utf-8"))
    cv = ex["answer"]["cable_view"]
    assert cv["kind"] == "map"
    assert [(w["a"], w["b"]) for w in cv["wires"]] == [(7, 4), (8, 5)]  # the card: GX 7 CAN-H, 8 CAN-L; Deye 4, 5
    assert cv["a"]["page"] == 2 and cv["b"]["page"] == 10  # MultiPlus-II: Victron's cable page
    assert set(ex["answer"]["cable"]["witness"]) == {"a", "b"}
    assert "stand_in" not in json.dumps(ex)  # the real saved answer of version 5, not a stand-in reply
    first = (APP / "first.js").read_text(encoding="utf-8")
    assert "pin 7 CAN-H, pin 8 CAN-L" in first and "4 CANH, 5 CANL" in first
