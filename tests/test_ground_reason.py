"""Found in our own test walk: a ground pin we leave empty says why, in one short sentence from our own rule
(engine/schema.py: a ground wire is drawn only when both papers name a CAN ground)."""
from engine import present

GROUND_RULE = "We draw a ground wire only when both papers name a CAN ground."


def _port(pins):
    return {"name": "VE.Can", "doc": "x-doc", "page": 2, "pins": pins}


def test_a_ground_pin_left_empty_gets_the_rule(monkeypatch):
    monkeypatch.setattr(present, "_table_rows", lambda port: {})
    monkeypatch.setattr(present, "_page", lambda port: 2)
    monkeypatch.setattr(present, "_printed", lambda port: port["pins"])
    item = present._leave_empty(_port({"3": "GND", "7": "CAN-H", "8": "CAN-L"}), "a", {7, 8})
    assert item["why"] == "Inverter pin 3: the paper prints GND. " + GROUND_RULE


def test_a_pin_that_is_no_ground_gets_no_rule(monkeypatch):
    monkeypatch.setattr(present, "_table_rows", lambda port: {})
    monkeypatch.setattr(present, "_page", lambda port: 2)
    monkeypatch.setattr(present, "_printed", lambda port: port["pins"])
    item = present._leave_empty(_port({"1": "485-B", "4": "CAN-H", "5": "CAN-L"}), "b", {4, 5})
    assert GROUND_RULE not in item["why"]
