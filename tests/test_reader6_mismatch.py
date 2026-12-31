"""The words "Both manuals print pins, but they do
not match" is shown only when that is true: both ports print a CAN-H pin and a CAN-L pin we can read."""
import pytest

from engine import present


@pytest.fixture(autouse=True)
def no_pages(monkeypatch):  # stand-in papers: no page to read
    monkeypatch.setattr(present, "_printed", lambda port: port["pins"])
    monkeypatch.setattr(present, "_paper", lambda port, side, used: {"side": side})

PAIR = {"inverter": {"brand": "Brand", "model": "KH10"}, "battery": {"brand": "Brand", "model": "LV5200"}}
A = {"doc": "some-inverter", "page": 30, "name": "BMS", "pins": {"4": "CANL", "5": "CANH", "2": "GND"}}


def silent(b_pins):
    b = {"doc": "some-battery", "page": 8, "name": "CAN / RS485 Port", "pins": b_pins}
    return {"wires_answer": "papers_silent", "wires": None, "a_port": A, "b_port": b,
            "manuals": {"a": "some-inverter", "b": "some-battery"}}


def test_a_table_with_no_can_pins_we_read_is_not_called_a_mismatch():
    v = present.cable_view(silent({"1": "RS485-B", "2": "RS485-A", "6": "GND"}), PAIR)
    assert "do not match" not in v["summary"] and "do not match" not in v["caption"]
    assert v["summary"] == ("The battery's manual prints a pin table, but we found no CAN-H and CAN-L pins in it, "
                            "so we draw no wire.")


def test_two_tables_with_can_pins_and_no_wire_say_our_check_stopped_it():
    """When both tables hold a CAN-H and a CAN-L pin a cable can always be made,
    crossed if need be. So "they do not match" is never true there: our own check stopped the cable."""
    v = present.cable_view(silent({"4": "CANH", "5": "CANL"}), PAIR)
    assert v["summary"] == "Both manuals print CAN pins, but our check could not confirm them, so we draw no wire."
    assert v["caption"] == "No wire: our check could not confirm the pins."


def test_no_screen_text_says_the_pins_do_not_match():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    for f in ("engine/present.py", "app/app.js", "app/index.html"):
        text = (root / f).read_text(encoding="utf-8")
        assert "do not match" not in text and "pins that match" not in text, f
