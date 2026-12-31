"""The port choice offered a "6pin Terminal" (practice row C7, page 45 of the
battery manual), and the map always draws two 8 pin network plugs. A port that the paper names as another connector
keeps its place, says it is not a network plug, and is never drawn as an 8 pin plug. A name that says nothing of the
kind: as today."""
from pathlib import Path

import pytest

from engine import present

PAIR = {"inverter": {"brand": "Brand", "model": "INV5"}, "battery": {"brand": "Brand", "model": "BAT5"}}
A = {"doc": "some-inverter", "page": 51, "name": "BMS", "pins": {"4": "CAN-H", "5": "CAN-L"}}


@pytest.fixture(autouse=True)
def no_pages(monkeypatch):  # stand-in papers: no page to read
    monkeypatch.setattr(present, "_printed", lambda port: port["pins"])
    monkeypatch.setattr(present, "_paper", lambda port, side, used: {"side": side})
    monkeypatch.setattr(present, "_witnessed", lambda cable: True)  # the second reader agrees


@pytest.mark.parametrize("name,kind", [("6pin Terminal", "6 pin terminal"), ("4-pin plug", "4 pin plug"),
                                       ("CAN screw terminal", "screw terminal"), ("Terminal block X3", "terminal")])
def test_a_name_that_says_another_connector_is_not_a_network_plug(name, kind):
    assert present.not_plug(name) == kind


@pytest.mark.parametrize("name", ["BMS", "CAN/RS485", "Inverter Communication Port (RJ45)", "8pin RJ45", "INV COM Port",
                                  "BMS port (8 pin)", "Debug Port"])
def test_a_plain_port_name_is_drawn_as_today(name):
    assert present.not_plug(name) is None


def wired(b_name):
    b = {"doc": "some-battery", "page": 45, "name": b_name, "pins": {"4": "CAN2L", "5": "CAN2H", "3": "COM_SGND"}}
    return {"wires_answer": "map", "a_port": A, "b_port": b,
            "wires": [{"signal": "CAN-H", "a_pin": 4, "b_pin": 5}, {"signal": "CAN-L", "a_pin": 5, "b_pin": 4}],
            "manuals": {"a": "some-inverter", "b": "some-battery"}}


def test_a_terminal_answer_says_so_and_has_no_plug():
    v = present.cable_view(wired("6pin Terminal"), PAIR)
    assert v["kind"] == "map"
    assert v["not_plug"] == [{"side": "b", "say": "The battery's port is a 6 pin terminal, not a network plug. "
                                                  "Join the pins as its table shows."}]


def test_a_plug_answer_is_as_today():
    v = present.cable_view(wired("CAN/RS485"), PAIR)
    assert v["kind"] == "map" and "not_plug" not in v


def test_the_app_draws_no_plug_for_a_terminal():
    js = (Path(__file__).resolve().parent.parent / "app" / "app.js").read_text(encoding="utf-8")
    assert "v.not_plug" in js and "notPlug(v)" in js


def test_a_wired_pin_given_as_text_is_never_listed_to_leave_empty():
    """Practice row C7, the port picked from a choice: its wire pins come as text ("4"), and both sides then listed
    their wired pins under "Leave these pins empty"."""
    cable = wired("CAN/RS485")
    cable["wires"] = [{"signal": "CAN-H", "a_pin": "4", "b_pin": "5"}, {"signal": "CAN-L", "a_pin": "5", "b_pin": "4"}]
    v = present.cable_view(cable, PAIR)
    empty = {(x["side"], n) for x in v["leave_empty"] for n in x.get("pins") or []}
    assert not {("Inverter", 4), ("Inverter", 5), ("Battery", 4), ("Battery", 5)} & empty


def test_a_terminal_answer_says_join_the_wires_not_plug_in():
    """a terminal has no plug, so the check says "before you join the wires"."""
    v = present.cable_view(wired("6pin Terminal"), PAIR)
    assert v["check"] == "Check these pins against the two makers' pages before you join the wires."
    assert present.cable_view(wired("CAN/RS485"), PAIR)["check"] == present.SAY_CHECK


def test_the_terminal_drawing_does_not_say_the_wires_twice():
    """the line "CAN high: pin 4 to pin 5 ..." stood left and right. The left one stays."""
    js = (Path(__file__).resolve().parent.parent / "app" / "app.js").read_text(encoding="utf-8")
    body = js[js.index("function notPlug(v)"):js.index("function askBox(v)")]
    assert "v.caption" not in body
