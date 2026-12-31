"""Which end is pin 1 (the worst fault our own test walk found). The lower plug of our drawing has its cable up, so a person
who holds a real plug as drawn, clip away, counts from the wrong end. Every answer that draws a wire says, at the
drawing, how to hold each plug: clip away, cable down, pin 1 on the left (ICC's help page says the same). A manual
whose own plug picture numbers the pins another way gets no such line (docs/PIN-ONE.md holds the table), and a port
that is not an 8 pin network plug is never drawn, so it gets none either."""
import json
import re
from pathlib import Path

import pytest

from engine import docs, present

ROOT = Path(__file__).resolve().parent.parent
PAIR = {"inverter": {"brand": "Brand", "model": "INV5"}, "battery": {"brand": "Brand", "model": "BAT5"}}
SAY = "Pin 1: hold each plug with its clip away from you and its cable down. Pin 1 is on the left."


@pytest.fixture(autouse=True)
def no_pages(monkeypatch):  # stand-in papers: no page to read
    monkeypatch.setattr(present, "_printed", lambda port: port["pins"])
    monkeypatch.setattr(present, "_paper", lambda port, side, used: {"side": side})
    monkeypatch.setattr(present, "_witnessed", lambda cable: True)


def wired(b_name="CAN/RS485", a_doc="some-inverter", b_doc="some-battery"):
    a = {"doc": a_doc, "page": 51, "name": "BMS", "pins": {"4": "CAN-H", "5": "CAN-L"}}
    b = {"doc": b_doc, "page": 45, "name": b_name, "pins": {"4": "CAN-H", "5": "CAN-L"}}
    return {"wires_answer": "map", "a_port": a, "b_port": b,
            "wires": [{"signal": "CAN-H", "a_pin": 4, "b_pin": 4}, {"signal": "CAN-L", "a_pin": 5, "b_pin": 5}],
            "manuals": {"a": a_doc, "b": b_doc}}


def test_a_drawn_cable_says_which_end_is_pin_1():
    v = present.cable_view(wired(), PAIR)
    assert v["kind"] == "map" and v["pin_one"] == SAY == present.SAY_PIN_ONE


def test_a_terminal_is_not_drawn_so_it_has_no_pin_1_line():
    assert "pin_one" not in present.cable_view(wired("6pin Terminal"), PAIR)


def test_a_manual_that_numbers_its_plug_another_way_gets_no_line(monkeypatch):
    monkeypatch.setattr(present, "PIN_ONE_OTHER_WAY", {"some-battery"})
    assert "pin_one" not in present.cable_view(wired(), PAIR)


def test_every_held_manual_is_in_the_pin_1_table():
    table = (ROOT / "docs" / "PIN-ONE.md").read_text(encoding="utf-8")
    listed = set(re.findall(r"^\| `([a-z0-9.\-]+)` \|", table, re.M))
    held = json.loads((ROOT / "data" / "manuals.json").read_text(encoding="utf-8"))  # other tests add practice manuals to docs.FILES
    manuals = {d for d in held if not d.startswith("_")}
    assert manuals <= {d for d, f in docs.FILES.items() if f.startswith("manuals/")}
    assert manuals <= listed, sorted(manuals - listed)
    other = set(re.findall(r"^\| `([a-z0-9.\-]+)` \|[^\n]*\| other way \|", table, re.M))
    assert other == set(present.PIN_ONE_OTHER_WAY)


def test_the_app_draws_the_line_and_its_icon_at_the_drawing():
    js = (ROOT / "app" / "app.js").read_text(encoding="utf-8")
    body = js[js.index("function drawing(v)"):js.index("function notPlug(v)")]
    assert "v.pin_one" in body and 'class="pin-one"' in body and "pinOneIcon" in body
    assert "window.pinOneIcon" in (ROOT / "app" / "plug.js").read_text(encoding="utf-8")


def test_the_example_that_draws_a_wire_carries_the_line():
    """victron-deye draws the cable; felicity-deye draws no wire (its inverter's manual prints no pins), so no line."""
    assert SAY in (ROOT / "app" / "examples" / "victron-deye.json").read_text(encoding="utf-8")
    assert SAY not in (ROOT / "app" / "examples" / "felicity-deye.json").read_text(encoding="utf-8")
