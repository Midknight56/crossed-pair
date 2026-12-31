import pytest
"""Rules A and B. A: a paper with two inverter ports of different CAN pins gives no
single cable; it names both ports and asks. B: two papers for one model with different CAN pins do the same."""
from engine import cable
from engine.schema import norm_signal, validate_wiring, wires_for_port


@pytest.fixture(autouse=True)
def _no_witness_on_made_up_papers(monkeypatch):
    """These tests use made-up papers with no file; the second witness has its own tests (tests/test_witness.py)."""
    from engine import witness
    monkeypatch.setattr(witness, "check", lambda client, out: out)


INV = {"doc": "inv", "page": 5, "name": "BMS", "pins": {"4": "CAN-H", "5": "CAN-L"}}
P38 = {"doc": "bat", "page": 38, "name": "INV COM Port", "use": "communicate with the inverter",
       "pins": {"4": "CAN2H", "5": "CAN2L", "1": "RS485B"}}
P39 = {"doc": "bat", "page": 39, "name": "Inverter Communication Port", "use": "communicate with the inverter",
       "pins": {"7": "CAN2H", "8": "CAN2L"}}
LINK = {"doc": "bat", "page": 39, "name": "Link Port", "use": "for parallel use between batteries",
        "pins": {"1": "CANH", "2": "CANL"}}
PAGES = {("inv", 5): "", ("bat", 38): "", ("bat", 39): ""}


def raw(b_ports, wires=None):
    return {"a_ports": [INV], "b_ports": b_ports, "wires_answer": "map",
            "wires": wires or [{"signal": "CAN-H", "a_pin": 4, "b_pin": 4}, {"signal": "CAN-L", "a_pin": 5, "b_pin": 5}]}


def test_a_numbered_can_label_is_still_can():
    assert norm_signal("CAN2H") == "CANH" and norm_signal("CAN2L") == "CANL" and norm_signal("CAN1-H") == "CANH"


def test_two_inverter_ports_with_other_can_pins_give_no_single_cable():
    out = validate_wiring(raw([P38, P39]), PAGES)
    assert out["wires_answer"] == "choose_port" and out["wires"] is None
    ch = out["port_choice"]
    assert ch["side"] == "b"
    assert [(p["name"], p["page"], p["can_h"], p["can_l"]) for p in ch["ports"]] == [
        ("INV COM Port", 38, 4, 5), ("Inverter Communication Port", 39, 7, 8)]


def test_a_port_for_parallel_use_is_not_an_inverter_port():
    out = validate_wiring(raw([P38, LINK]), PAGES)
    assert out["wires_answer"] == "map"
    assert out["b_port"]["name"] == "INV COM Port"
    assert [(w["a_pin"], w["b_pin"]) for w in out["wires"]] == [(4, 4), (5, 5)]


def test_the_same_layout_printed_twice_is_one_cable():
    twin = dict(P38, page=39, name="INV COM Port (terminal)")
    out = validate_wiring(raw([P38, twin]), PAGES)
    assert out["wires_answer"] == "map"


def test_after_the_pick_the_code_draws_the_cable_for_that_port():
    out = validate_wiring(raw([P38, P39]), PAGES)
    picked = wires_for_port(out, "Inverter Communication Port")
    assert picked["wires_answer"] == "map"
    assert [(w["signal"], w["a_pin"], w["b_pin"]) for w in picked["wires"]] == [("CANH", 4, 7), ("CANL", 5, 8)]
    assert picked["b_port"]["page"] == 39


def test_the_single_port_form_still_works():
    r = {"a_port": INV, "b_port": P38, "wires_answer": "map",
         "wires": [{"signal": "CAN-H", "a_pin": 4, "b_pin": 4}, {"signal": "CAN-L", "a_pin": 5, "b_pin": 5}]}
    assert validate_wiring(r, PAGES)["wires_answer"] == "map"


# Rule B: two papers for one model

PAIR = {"inverter": {"brand": "Victron Energy", "model": "MultiPlus-II 48/5000"},
        "battery": {"brand": "Pytes", "model": "E-BOX 48100R"}}


def fake_reader(layouts):
    calls = []

    def read(client, pair, a_doc, a_pages, b_doc, b_pages, link=None):
        calls.append(b_doc)
        h, l = layouts[b_doc]
        return {"wires_answer": "map", "a_port": {"doc": a_doc, "page": 1, "name": "VE.Can", "pins": {7: "CAN-H", 8: "CAN-L"}},
                "b_port": {"doc": b_doc, "page": 2, "name": "CAN", "pins": {h: "CANH", l: "CANL"}},
                "wires": [{"signal": "CANH", "a_pin": 7, "b_pin": h}, {"signal": "CANL", "a_pin": 8, "b_pin": l}],
                "settings": [], "left_out": [], "calls": [0.005]}
    return read, calls


def setup(monkeypatch, layouts):
    monkeypatch.setattr(cable, "COVERS", {"vic": ("inverter", "victron", ["MultiPlus-II 48/5000"]),
                                          "pytes-2025": ("battery", "pytes", ["E-BOX 48100R"]),
                                          "pytes-2022": ("battery", "pytes", ["E-BOX 48100R"])})
    monkeypatch.setattr(cable, "DATES", {"pytes-2025": "April 2025", "pytes-2022": "15 Feb 2022"})
    monkeypatch.setattr(cable, "page_texts", lambda d: {1: "x", 2: "y"})
    read, calls = fake_reader(layouts)
    monkeypatch.setattr(cable, "read_wiring", read)
    return calls


def test_two_papers_with_other_pins_give_no_single_cable(monkeypatch):
    calls = setup(monkeypatch, {"pytes-2025": (4, 5), "pytes-2022": (3, 4)})
    out = cable.read_cable(None, PAIR, link="CAN")
    assert out["wires_answer"] == "choose_paper" and out["wires"] is None
    ch = out["paper_choice"]
    assert ch["side"] == "b"
    assert [(p["doc"], p["date"], p["can_h"], p["can_l"]) for p in ch["papers"]] == [
        ("pytes-2025", "April 2025", 4, 5), ("pytes-2022", "15 Feb 2022", 3, 4)]
    assert ch["say"] == "Look at the version or the date of your own battery."
    assert sorted(calls) == ["pytes-2022", "pytes-2025"] and out["calls"] == [0.005, 0.005]


def test_two_papers_that_agree_give_one_cable(monkeypatch):
    setup(monkeypatch, {"pytes-2025": (4, 5), "pytes-2022": (4, 5)})
    out = cable.read_cable(None, PAIR, link="CAN")
    assert out["wires_answer"] == "map"


def test_the_picked_paper_alone_is_read(monkeypatch):
    calls = setup(monkeypatch, {"pytes-2025": (4, 5), "pytes-2022": (3, 4)})
    out = cable.read_cable(None, PAIR, link="CAN", paper="pytes-2022")
    assert calls == ["pytes-2022"]
    assert [(w["a_pin"], w["b_pin"]) for w in out["wires"]] == [(7, 3), (8, 4)]


# Practice on Luxpower LXP 3-6K (25 Dec 2026, results/practice-ports/nebius-20261225-143402.jsonl) found three faults.

def test_a_label_that_starts_with_its_box_is_still_its_signal():
    assert norm_signal("BAT CAN H") == "CANH" and norm_signal("BAT CAN L") == "CANL"
    assert norm_signal("BAT 485 B") == "RS485B" and norm_signal("INV CAN-H") == "CANH"


LUX_RED = {"doc": "inv", "page": 5, "name": "Battery Communication", "use": "",
           "pins": {"3": "BAT CAN L", "4": "BAT CAN H", "8": "GND-S"}}
LUX_BLUE = {"doc": "inv", "page": 5, "name": "Battery Communication", "use": "",
            "pins": {"4": "BAT CAN H", "5": "BAT CAN L", "6": "GND-S"}}
PYL = {"doc": "bat", "page": 38, "name": "Link Port", "use": "For connection to LV-HUB, inverter, or upper battery",
       "pins": {"4": "CAN-H", "5": "CAN-L", "6": "CAN-GND"}}


def test_two_layouts_with_one_printed_name_and_no_printed_words_are_unsure():
    # Was "told apart by their pins" (rule A). Later: a person cannot see pins; with no
    # printed words that tell the layouts apart the answer is unsure.
    out = validate_wiring({"a_ports": [LUX_RED, LUX_BLUE], "b_ports": [PYL], "wires_answer": "map", "wires": []}, PAGES)
    assert out["wires_answer"] == "unsure"


def test_the_picked_layout_draws_its_own_wires():
    red, blue = dict(LUX_RED, tell_apart="Red color switch"), dict(LUX_BLUE, tell_apart="Blue color switch")
    pages = dict(PAGES)
    pages[(LUX_RED["doc"], LUX_RED["page"])] = LUX_PAGE
    out = validate_wiring({"a_ports": [red, blue], "b_ports": [PYL], "wires_answer": "map", "wires": []}, pages)
    picked = wires_for_port(out, "Blue color switch")
    assert [(w["a_pin"], w["b_pin"]) for w in picked["wires"]] == [(4, 4), (5, 5)]


def test_a_link_port_that_names_the_inverter_is_a_port_for_the_inverter():
    other = {"doc": "bat", "page": 39, "name": "CAN", "use": "", "pins": {"1": "CANH", "2": "CANL"}}
    out = validate_wiring({"a_ports": [INV], "b_ports": [PYL, other], "wires_answer": "map", "wires": []}, PAGES)
    assert out["wires_answer"] == "choose_port"
    assert [p["name"] for p in out["port_choice"]["ports"]] == ["Link Port", "CAN"]


def test_a_ground_wire_is_drawn_only_when_both_papers_name_a_can_ground():
    pyl = dict(PYL, pins={"4": "CAN-H", "5": "CAN-L", "6": "CAN-GND"})
    base = {"a_ports": [LUX_BLUE], "b_ports": [pyl], "wires_answer": "map",
            "wires": [{"signal": "CAN-H", "a_pin": 4, "b_pin": 4}, {"signal": "CAN-L", "a_pin": 5, "b_pin": 5},
                      {"signal": "GND", "a_pin": 6, "b_pin": 6}]}
    out = validate_wiring(base, PAGES)  # GND-S to CAN-GND: left out, the CAN wires stand
    assert out["wires_answer"] == "map" and [(w["a_pin"], w["b_pin"]) for w in out["wires"]] == [(4, 4), (5, 5)]
    assert "CAN ground" in out["left_out"][0]["why"]
    plain = {"a_ports": [dict(INV, pins={"4": "CAN-H", "5": "CAN-L", "6": "GND"})],
             "b_ports": [dict(P38, pins={"4": "CAN-H", "5": "CAN-L", "6": "GND"})], "wires_answer": "map",
             "wires": base["wires"]}
    out = validate_wiring(plain, PAGES)  # GND to GND: a plain ground is not named a CAN ground
    assert len(out["wires"]) == 2 and len(out["left_out"]) == 1
    both = {"a_ports": [dict(INV, pins={"4": "CAN-H", "5": "CAN-L", "6": "CAN-GND"})], "b_ports": [pyl],
            "wires_answer": "map", "wires": base["wires"]}
    out = validate_wiring(both, PAGES)
    assert [(w["a_pin"], w["b_pin"]) for w in out["wires"]] == [(4, 4), (5, 5), (6, 6)]


LUX_PAGE = "Connection between inverter and battery Pin Function Red color switch Blue color switch ON 1 2"


def lux_raw(red_words="Red color switch", blue_words="Blue color switch"):
    return {"a_ports": [{"doc": "inv", "page": 7, "name": "Battery Communication", "tell_apart": red_words,
                         "pins": {"3": "BAT CAN L", "4": "BAT CAN H"}},
                        {"doc": "inv", "page": 7, "name": "Battery Communication", "tell_apart": blue_words,
                         "pins": {"4": "BAT CAN H", "5": "BAT CAN L"}}],
            "b_ports": [{"doc": "bat", "page": 19, "name": "Link Port", "pins": {"4": "CAN-H", "5": "CAN-L"}}],
            "wires_answer": "map", "wires": [{"signal": "CANH", "a_pin": 4, "b_pin": 4}, {"signal": "CANL", "a_pin": 5, "b_pin": 5}]}


def test_two_layouts_of_one_port_are_named_by_the_papers_own_words():
    out = validate_wiring(lux_raw(), {("inv", 7): LUX_PAGE, ("bat", 19): ""})
    assert out["wires_answer"] == "choose_port"
    assert [p["name"] for p in out["port_choice"]["ports"]] == ["Red color switch", "Blue color switch"]
    assert out["port_choice"]["told_apart_by_print"] is True


def test_two_layouts_with_no_printed_words_to_tell_them_apart_are_unsure():
    out = validate_wiring(lux_raw("", ""), {("inv", 7): LUX_PAGE, ("bat", 19): ""})
    assert out["wires_answer"] == "unsure" and out["wires"] is None
    assert out["unsure"]["text"] == ("This paper prints two layouts for this port and no words that tell them apart. "
                                     "Read it here:")
    assert out["unsure"]["doc"] == "inv" and out["unsure"]["page"] == 7


def test_words_that_are_not_on_the_page_do_not_count():
    out = validate_wiring(lux_raw("Red switch up", "Blue switch down"), {("inv", 7): LUX_PAGE, ("bat", 19): ""})
    assert out["wires_answer"] == "unsure"
