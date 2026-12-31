"""two small rules found by C4 and S2."""
from engine.schema import norm_signal, validate_wiring

PAGES = {("inv", 1): "", ("bat", 2): ""}


def test_hi_and_lo_are_can_high_and_low():
    for lab in ("CAN Hi", "CAN HI", "CAN-Hi", "CAN_HI", "CANHi", "CAN High"):
        assert norm_signal(lab) == "CANH", lab
    for lab in ("CAN Lo", "CAN LO", "CAN-Lo", "CAN_LO", "CANLo", "CAN Low"):
        assert norm_signal(lab) == "CANL", lab


def test_can_plus_and_minus_stay_unknown():
    assert norm_signal("CAN+") not in ("CANH", "CANL")
    assert norm_signal("CAN-") not in ("CANH", "CANL")


def raw(extra):
    return {"a_ports": [{"doc": "inv", "page": 1, "name": "VE.Can", "pins": {"3": "NET-C (V-)", "7": "CAN-H", "8": "CAN-L", "1": "RS485A"}}],
            "b_ports": [{"doc": "bat", "page": 2, "name": "CAN", "pins": {"1": "CAN-H", "2": "CAN-L", "3": "GND", "5": "485-A"}}],
            "wires_answer": "map", "wires": [{"signal": "CAN-H", "a_pin": 7, "b_pin": 1}, {"signal": "CAN-L", "a_pin": 8, "b_pin": 2}] + extra}


def test_a_wire_that_is_not_can_is_left_out_and_the_map_stands():
    out = validate_wiring(raw([{"signal": "GND", "a_pin": 3, "b_pin": 3}, {"signal": "RS485A", "a_pin": 1, "b_pin": 5}]), PAGES)
    assert out["wires_answer"] == "map"
    assert [(w["a_pin"], w["b_pin"]) for w in out["wires"]] == [(7, 1), (8, 2)]
    assert len(out["left_out"]) == 2 and all(lo["why"] for lo in out["left_out"])


def test_a_can_wire_onto_another_signal_still_drops_the_map():
    r = raw([])
    r["wires"][1]["b_pin"] = 3  # CAN-L onto GND
    assert validate_wiring(r, PAGES)["wires_answer"] == "papers_silent"
