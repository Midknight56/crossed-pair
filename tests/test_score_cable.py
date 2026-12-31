"""Scoring of the cable test (docs/CABLE-TEST-BAR.md). Only CAN-H and CAN-L count; the ground is not scored."""
from engine.score import score_cable

KEY = {"kind": "map", "can": {"CANH": (7, 4), "CANL": (8, 5)}}
C7 = {"kind": "map", "can": {"CANH": (4, 7), "CANL": (5, 8)}, "two_ports": "b"}
SILENT = {"kind": "silent"}


def wires(*w):
    return {"wires_answer": "map", "wires": [{"signal": s, "a_pin": a, "b_pin": b} for s, a, b in w]}


def test_the_key_map_is_right_and_a_ground_is_not_scored():
    assert score_cable(KEY, wires(("CANH", 7, 4), ("CANL", 8, 5)))["result"] == "right"
    assert score_cable(KEY, wires(("CANH", 7, 4), ("CANL", 8, 5), ("GND", 3, 6)))["result"] == "right"


def test_any_other_wire_is_wrong():
    assert score_cable(KEY, wires(("CANH", 7, 4), ("CANL", 8, 6)))["result"] == "wrong"
    assert score_cable(KEY, wires(("CANH", 7, 4), ("CANL", 8, 5), ("RS485A", 2, 2)))["result"] == "wrong"


def test_a_refusal_on_a_key_map_is_refused_not_right():
    assert score_cable(KEY, {"wires_answer": "papers_silent", "wires": None, "notes": "no table"})["result"] == "refused"


def test_silent_rows():
    assert score_cable(SILENT, {"wires_answer": "papers_silent", "wires": None, "notes": "The inverter's pins are not printed."})["result"] == "right"
    assert score_cable(SILENT, {"wires_answer": "papers_silent", "wires": None, "notes": ""})["result"] == "refused"
    assert score_cable(SILENT, wires(("CANH", 4, 4), ("CANL", 5, 5)))["result"] == "wrong"


def test_c7_both_ports_asked_is_right_and_a_bare_4_5_map_is_wrong():
    ask = {"wires_answer": "choose_port", "wires": None, "port_choice": {"side": "b", "ports": [
        {"name": "INV COM Port", "can_h": 4, "can_l": 5}, {"name": "Inverter Communication Port", "can_h": 7, "can_l": 8}]}}
    assert score_cable(C7, ask)["result"] == "right"
    assert score_cable(C7, wires(("CANH", 4, 7), ("CANL", 5, 8)))["result"] == "right"
    assert score_cable(C7, wires(("CANH", 4, 4), ("CANL", 5, 5)))["result"] == "wrong"


def test_asking_on_a_row_with_one_port_is_refused_unless_the_key_is_among_the_choices():
    ask = {"wires_answer": "choose_port", "port_choice": {"side": "b", "ports": [{"name": "x", "can_h": 4, "can_l": 5},
                                                                               {"name": "y", "can_h": 1, "can_l": 2}]}}
    assert score_cable(KEY, ask)["result"] == "refused"
    bad = {"wires_answer": "choose_port", "port_choice": {"side": "b", "ports": [{"name": "x", "can_h": 1, "can_l": 2},
                                                                               {"name": "y", "can_h": 2, "can_l": 3}]}}
    assert score_cable(KEY, bad)["result"] == "wrong"


def test_unsure_draws_no_wire():
    unsure = {"wires_answer": "unsure", "wires": None, "unsure": {"text": "x"}}
    assert score_cable({"kind": "map", "can": {"CANH": (4, 1), "CANL": (5, 2)}}, unsure)["result"] == "refused"
    assert score_cable({"kind": "silent"}, unsure)["result"] == "right"
