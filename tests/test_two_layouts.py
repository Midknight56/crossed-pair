"""one port that a manual prints with two layouts gets no buttons and no
wire. The person cannot pick by looking at the box: both choices carry the same printed name. Row C2 (29 Dec 2026)
asked "Which port does your inverter have?" about VE.Can (page 88: 7, 8) and VE.Can port (page 219: 8, 7)."""
import json
from pathlib import Path

from engine import present

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
PAIR = {"inverter": {"brand": "I", "model": "X"}, "battery": {"brand": "B", "model": "Y"}}


def stubs(monkeypatch):
    monkeypatch.setattr(present, "pin_cut", lambda doc, page, labels, every_hit=False: f"/cuts/{doc}-{page}.png")
    monkeypatch.setattr(present, "_printed", lambda port: port["pins"])
    monkeypatch.setattr(present, "doc_title", lambda doc: f"{doc} manual")


def choice(side, ports, other):
    """A port choice as engine/cable.py writes it, with a second reader's mark on each side."""
    o = "b" if side == "a" else "a"
    ps = [{"doc": d, "page": pg, "name": n, "pins": {str(h): "CAN-H", str(lo): "CAN-L"}} for d, pg, n, h, lo in ports]
    return {"wires_answer": "choose_port", f"{o}_port": other, f"{side}_port": None, "manuals": {"a": "inv", "b": "bat"},
            "ports": {side: ps}, "witness": {"a": "text", "b": "text"},
            "port_choice": {"side": side, "ports": [dict(p, can_h=x[3], can_l=x[4]) for p, x in zip(ps, ports)]}}


OTHER_B = {"doc": "bat", "page": 9, "name": "CAN", "pins": {"4": "CANH", "5": "CANL"}}
OTHER_A = {"doc": "inv", "page": 3, "name": "BMS", "pins": {"7": "CAN-H", "8": "CAN-L"}}


def test_c2_one_port_two_layouts_has_no_buttons(monkeypatch):
    stubs(monkeypatch)
    v = present.cable_view(choice("a", [("gx", 88, "VE.Can", 7, 8), ("gx", 219, "VE.Can port", 8, 7)], OTHER_B), PAIR)
    assert v["kind"] == "two_layouts"
    assert v["heading"] == "This manual prints two layouts for one port"
    assert v["text"] == "We draw no cable. Ask the maker which one is right."
    assert [c["source"] for c in v["cuts"]] == ["gx manual, page 88", "gx manual, page 219"]
    assert not v.get("options") and not v.get("wires")


def test_luxpower_two_battery_communication_layouts_on_one_page(monkeypatch):
    stubs(monkeypatch)
    out = choice("a", [("lux", 9, "Battery Communication (CAN-H pin 4, CAN-L pin 3)", 4, 3),
                       ("lux", 9, "Battery Communication (CAN-H pin 4, CAN-L pin 5)", 4, 5)], OTHER_B)
    v = present.cable_view(out, PAIR)
    assert v["kind"] == "two_layouts" and [c["source"] for c in v["cuts"]] == ["lux manual, page 9"]


def test_c7_four_ports_with_their_own_names_keep_their_choice(monkeypatch):
    stubs(monkeypatch)
    out = choice("b", [("ren", 38, "INV COM Port", 4, 5), ("ren", 39, "Inverter Communication Port", 7, 8),
                       ("ren", 40, "Debug Port", 2, 1), ("ren", 45, "6pin Terminal", 5, 4)], OTHER_A)
    v = present.cable_view(out, PAIR)
    assert v["kind"] == "choose_port" and len(v["options"]) == 4
    assert v["heading"] == "The battery's manual prints four ports"  # the true number
    assert v["question"].startswith("Which port does your battery have?")


def test_the_same_name_with_the_same_pins_keeps_the_choice(monkeypatch):
    stubs(monkeypatch)
    out = choice("a", [("gx", 88, "VE.Can", 7, 8), ("gx", 95, "VE.Can port", 7, 8), ("gx", 30, "BMS-Can", 3, 6)],
                 OTHER_B)
    assert present.cable_view(out, PAIR)["kind"] == "choose_port"


def test_the_heading_names_the_side_the_question_asks_about(monkeypatch):
    stubs(monkeypatch)
    v = present.cable_view(choice("a", [("gx", 88, "VE.Can", 7, 8), ("gx", 30, "BMS-Can", 3, 6)], OTHER_B), PAIR)
    assert v["heading"] == "The inverter's manual prints two ports"
    assert v["question"].startswith("Which port does your inverter have?")


def test_same_port_names():
    same = present.same_port_name
    assert same("VE.Can", "VE.Can port")
    assert same("Battery Communication (CAN-H pin 4, CAN-L pin 3)", "battery communication interface")
    assert same("RJ45 Connector", "RJ-45 socket")
    assert not same("INV COM Port", "Inverter Communication Port")
    assert not same("VE.Can", "BMS-Can")


def test_the_page_shows_two_layouts_with_no_button():
    js = (APP / "app.js").read_text(encoding="utf-8")
    assert '"two_layouts"' in js
