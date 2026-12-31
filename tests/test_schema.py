import pytest

from engine.schema import VERDICTS, norm_signal, parse_json, validate_list_answer, validate_wiring

LIST_PAGES = {
    ("deye-0133", 3): "Brand Model RS485 or CAN Inverter Setup DYNESS B4850/A48100 PYLON\nUS2000B/US3000/US2000C/US3000C/\nUP5000 CAN 00",
}


def test_parse_json_strips_thinking_and_fences():
    text = "<think>hmm, the list</think>\n```json\n{\"verdict\": \"on_list\", \"evidence\": []}\n```"
    assert parse_json(text) == {"verdict": "on_list", "evidence": []}


def test_parse_json_gives_none_on_garbage():
    assert parse_json("no json here") is None


def test_unknown_verdict_is_refused():
    out = validate_list_answer({"verdict": "probably yes", "evidence": []}, LIST_PAGES)
    assert out["verdict"] == "papers_silent"
    assert any(d.startswith("verdict") for d in out["downgraded"])


def test_yes_without_evidence_becomes_refusal():
    out = validate_list_answer({"verdict": "on_list", "evidence": []}, LIST_PAGES)
    assert out["verdict"] == "papers_silent"


def test_yes_with_quote_not_on_page_becomes_refusal():
    raw = {"verdict": "on_list", "evidence": [{"doc": "deye-0133", "page": 3, "quote": "FELICITY LPBF48100"}]}
    out = validate_list_answer(raw, LIST_PAGES)
    assert out["verdict"] == "papers_silent"


def test_yes_with_quote_on_another_page_becomes_refusal():
    raw = {"verdict": "on_list", "evidence": [{"doc": "deye-0133", "page": 9, "quote": "PYLON US3000C"}]}
    out = validate_list_answer(raw, LIST_PAGES)
    assert out["verdict"] == "papers_silent"


def test_yes_with_real_quote_is_kept():
    raw = {"verdict": "on_list", "evidence": [{"doc": "deye-0133", "page": 3, "quote": "PYLON US3000C CAN 00"}]}
    out = validate_list_answer(raw, LIST_PAGES)
    assert out["verdict"] == "on_list"
    assert out["evidence"][0]["checked"] is True


def test_no_needs_no_quote():
    out = validate_list_answer({"verdict": "not_on_list", "evidence": []}, LIST_PAGES)
    assert out["verdict"] == "not_on_list"


def test_excluded_needs_a_real_quote_too():
    raw = {"verdict": "excluded", "evidence": [{"doc": "deye-0133", "page": 3, "quote": "not compatible"}]}
    assert validate_list_answer(raw, LIST_PAGES)["verdict"] == "papers_silent"


@pytest.mark.parametrize("a,b", [("CAN-H", "CANH"), ("CAN.H", "can_h"), ("485-A", "RS485-A"), ("485_B", "RS485 B"),
                                 ("CAN-GND", "CAN GND"), ("GND_485", "GND 485")])
def test_signal_names_normalise(a, b):
    assert norm_signal(a) == norm_signal(b)


def test_signal_names_stay_apart():
    assert norm_signal("CAN-H") != norm_signal("CAN-L")
    assert norm_signal("485-A") != norm_signal("485-B")


WIRE_PAGES = {
    ("deye-sun", 53): "RS485/CAN Pin 1 485_B 2 485_A 3 GND_485 4 CAN-H 5 CAN-L 6 GND_485 7 485_A 8 485_B",
    ("pylontech", 19): "Pin4 CAN-H Pin5 CAH-L CAN-L Pin6 CAN-GND",
}


def good_wiring():
    return {
        "a_port": {"doc": "deye-sun", "page": 53, "name": "BMS", "pins": {"1": "485_B", "2": "485_A", "4": "CAN-H", "5": "CAN-L"}},
        "b_port": {"doc": "pylontech", "page": 19, "name": "CAN", "pins": {"4": "CAN-H", "5": "CAN-L", "6": "CAN-GND"}},
        "wires_answer": "map",
        "wires": [{"signal": "CAN-H", "a_pin": 4, "b_pin": 4}, {"signal": "CAN-L", "a_pin": 5, "b_pin": 5}],
        "must_not": [{"side": "b", "pins": [1, 2, 3], "why": "shall be NULL", "doc": "pylontech", "page": 19}],
        "settings": [{"box": "inverter", "setting": "Lithium Mode 00", "doc": "deye-sun", "page": 37},
                     {"box": "battery", "setting": "Dip2 = 0"}],
    }


def test_good_wiring_is_kept_and_unpaged_setting_dropped():
    out = validate_wiring(good_wiring(), WIRE_PAGES)
    assert out["wires_answer"] == "map"
    assert len(out["wires"]) == 2
    assert [s["setting"] for s in out["settings"]] == ["Lithium Mode 00"]


def test_crossed_signal_refuses_the_whole_map():
    raw = good_wiring()
    raw["wires"][0]["b_pin"] = 5  # CAN-H onto CAN-L
    out = validate_wiring(raw, WIRE_PAGES)
    assert out["wires_answer"] == "papers_silent"
    assert out["wires"] is None


def test_wire_to_a_pin_missing_from_the_table_refuses_the_map():
    raw = good_wiring()
    raw["wires"].append({"signal": "GND", "a_pin": 6, "b_pin": 6})  # a side table has no pin 6
    out = validate_wiring(raw, WIRE_PAGES)
    assert out["wires_answer"] == "papers_silent"


def test_port_without_page_refuses_the_map():
    raw = good_wiring()
    del raw["b_port"]["page"]
    out = validate_wiring(raw, WIRE_PAGES)
    assert out["wires_answer"] == "papers_silent"


def test_port_on_a_page_not_sent_refuses_the_map():
    raw = good_wiring()
    raw["a_port"]["page"] = 12
    out = validate_wiring(raw, WIRE_PAGES)
    assert out["wires_answer"] == "papers_silent"


def test_model_refusal_is_kept_as_refusal():
    raw = {"a_port": None, "b_port": None, "wires_answer": "papers_silent", "wires": None, "settings": []}
    out = validate_wiring(raw, WIRE_PAGES)
    assert out["wires_answer"] == "papers_silent"


def test_verdict_names():
    assert VERDICTS == ("on_list", "not_on_list", "excluded", "papers_silent")


# P01 of the first test: a ground wire that joins two grounds with other names
# (GND_485 to CAN-GND) must not turn a right map into a refusal. The papers do not say the two grounds are one, so
# the ground wire is left out and the answer says so.

def p01_with_ground():
    raw = good_wiring()
    raw["a_port"]["pins"]["3"] = "GND_485"
    raw["wires"].append({"signal": "GND", "a_pin": 3, "b_pin": 6})
    return raw


def test_a_ground_joining_two_differently_named_grounds_is_left_out_and_the_map_stands():
    out = validate_wiring(p01_with_ground(), WIRE_PAGES)
    assert out["wires_answer"] == "map"
    assert [(w["a_pin"], w["b_pin"]) for w in out["wires"]] == [(4, 4), (5, 5)]
    assert out["left_out"] and out["left_out"][0]["a_pin"] == 3 and out["left_out"][0]["b_pin"] == 6
    assert "ground" in out["left_out"][0]["why"]


def test_a_map_of_grounds_only_is_still_a_refusal():
    raw = p01_with_ground()
    raw["wires"] = raw["wires"][-1:]
    out = validate_wiring(raw, WIRE_PAGES)
    assert out["wires_answer"] == "papers_silent" and out["wires"] is None


def test_a_ground_onto_a_signal_pin_still_refuses_the_whole_map():
    raw = p01_with_ground()
    raw["wires"][-1]["b_pin"] = 5  # GND_485 onto CAN-L
    out = validate_wiring(raw, WIRE_PAGES)
    assert out["wires_answer"] == "papers_silent"
