"""The answer screen V2: the server builds the view, the page only draws it."""
import pytest

from engine import present


@pytest.fixture(autouse=True)
def cables_shown(monkeypatch):
    """These tests are for the view once a secret run has passed and cables may be shown (present.CABLES_SHOWN)."""
    monkeypatch.setattr(present, "CABLES_SHOWN", True)

PAIR = {"inverter": {"brand": "Solis", "model": "S6-EH2P LV"}, "battery": {"brand": "Renon", "model": "Xcellent Plus"}}
A = {"doc": "inv", "page": 51, "name": "BMS", "pins": {4: "CAN-H", 5: "CAN-L"}}
B = {"doc": "bat", "page": 38, "name": "INV COM Port", "pins": {4: "CAN2H", 5: "CAN2L", 1: "RS485B"}}


def no_cut(monkeypatch, all_printed=True):
    """all_printed: these layout tests use made-up papers, so every pin name counts as printed on its page."""
    monkeypatch.setattr(present, "pin_cut", lambda doc, page, labels, every_hit=False: None)
    if all_printed:
        monkeypatch.setattr(present, "_printed", lambda port: port["pins"])
    monkeypatch.setattr(present, "doc_title", lambda doc: f"{doc} manual")


def test_a_map_gives_the_cable_both_papers_and_the_pins_to_leave_empty(monkeypatch):
    no_cut(monkeypatch)
    cable = {"wires_answer": "map", "a_port": A, "b_port": B, "witness": {"a": "text", "b": "text"},
             "wires": [{"signal": "CANH", "a_pin": 4, "b_pin": 4}, {"signal": "CANL", "a_pin": 5, "b_pin": 5}],
             "must_not": [{"side": "b", "pins": [1], "why": "RS485 pin, not CAN", "doc": "bat", "page": 38}],
             "left_out": [{"a_pin": 6, "b_pin": 6, "a_label": "GND", "b_label": "CAN-GND", "why": "ground left out"}],
             "settings": []}
    v = present.cable_view(cable, PAIR)
    assert v["kind"] == "map"
    assert v["heading"] == "The cable from the two manuals"
    assert [(w["signal"], w["a"], w["b"]) for w in v["wires"]] == [("CAN high", 4, 4), ("CAN low", 5, 5)]
    assert v["a"]["side"] == "Inverter" and v["a"]["port"] == "BMS" and v["a"]["doc"] == "inv manual" and v["a"]["page"] == 51
    assert v["papers"][0]["title"] == "Inverter: typed from its page"  # no_cut: no picture (3:19 PM, point 3)
    assert v["papers"][1]["used"] == [4, 5]
    # made by code from the pin table, not from the AI's "why"
    assert {"side": "Battery", "pins": [1], "why": "Battery pin 1: the paper prints RS485B.", "page": 38} in v["leave_empty"]
    assert any(e["why"] == "Inverter pin 6: ground left out" and e["pins"] == [6] for e in v["leave_empty"])
    assert v["caption"] == "CAN high: pin 4 to pin 4, CAN low: pin 5 to pin 5. Empty slots stay empty."


def test_a_silent_side_shows_its_port_empty_and_the_ask_the_maker_line(monkeypatch):
    no_cut(monkeypatch)
    cable = {"wires_answer": "papers_silent", "a_port": None, "b_port": B, "wires": None, "settings": [],
             "manuals": {"a": "inv", "b": "bat"}, "notes": "The inverter's pin table is not printed."}
    v = present.cable_view(cable, PAIR)
    assert v["kind"] == "silent"
    assert v["heading"] == "What the two manuals print"
    assert v["a"]["pins"] == {} and v["b"]["pins"]
    assert v["noport"] == "The inverter's manual we hold prints no pin table for this port."
    assert v["ask_maker"] == {"title": "Ask the maker of the inverter",
                              "line": "Hello. I want to join my S6-EH2P LV to a Renon Xcellent Plus battery with a data cable. "
                                      "Please send me the pin table of the BMS port of the S6-EH2P LV, so I can make that cable."}
    assert v["caption"] == "No wire: the inverter's pins are not printed."


def test_no_manual_at_all_says_so(monkeypatch):
    no_cut(monkeypatch)
    cable = {"wires_answer": "papers_silent", "wires": None, "a_port": None, "b_port": None, "calls": [],
             "reason": "We hold no manual for Solis S6-EH2P LV.", "manuals": {"a": None, "b": "bat"}}
    v = present.cable_view(cable, PAIR)
    assert v["kind"] == "no_manual" and v["text"] == "We hold no manual for Solis S6-EH2P LV."


def test_a_ruled_out_pair_gets_no_cable(monkeypatch):
    no_cut(monkeypatch)
    v = present.cable_view({"wires_answer": "not_drawn", "wires": None, "reason": "We draw no cable for this pair. "
                                                                                  "The maker says it does not fit."}, PAIR)
    assert v == {"kind": "not_drawn", "text": "We draw no cable for this pair. The maker says it does not fit."}


def test_two_ports_give_one_ready_view_per_port(monkeypatch):
    no_cut(monkeypatch)
    from engine.schema import validate_wiring
    p39 = {"doc": "bat", "page": 39, "name": "Inverter Communication Port", "pins": {"7": "CAN2H", "8": "CAN2L"}}
    raw = {"a_ports": [dict(A, pins={"4": "CAN-H", "5": "CAN-L"})], "b_ports": [dict(B, pins={"4": "CAN2H", "5": "CAN2L"}), p39],
           "wires_answer": "map", "wires": []}
    cable = validate_wiring(raw, {("inv", 51): "", ("bat", 38): "", ("bat", 39): ""})
    cable["witness"] = {"a": "text", "b": "text"}  # both sides passed the second reader (engine.witness.check)
    v = present.cable_view(cable, PAIR)
    assert v["kind"] == "choose_port"
    assert v["heading"] == "The battery's manual prints two ports"  # the side asked about
    assert v["question"] == "Which port does your battery have? Look for the printed name on the battery."
    names = [o["name"] for o in v["options"]]
    assert names == ["INV COM Port", "Inverter Communication Port"]
    assert [(w["a"], w["b"]) for w in v["options"][1]["view"]["wires"]] == [(4, 7), (5, 8)]
    assert v["options"][0]["label"] == "INV COM Port, page 38: CAN-H pin 4, CAN-L pin 5"


def test_two_papers_give_one_ready_view_per_paper(monkeypatch):
    no_cut(monkeypatch)
    out25 = {"wires_answer": "map", "witness": {"a": "text", "b": "text"}, "a_port": A, "b_port": dict(B, doc="p25"),
             "wires": [{"signal": "CANH", "a_pin": 4, "b_pin": 4}, {"signal": "CANL", "a_pin": 5, "b_pin": 5}], "settings": []}
    out22 = {"wires_answer": "map", "witness": {"a": "text", "b": "text"}, "a_port": A, "b_port": {"doc": "p22", "page": 20, "name": "CAN", "pins": {3: "CANH", 4: "CANL"}},
             "wires": [{"signal": "CANH", "a_pin": 4, "b_pin": 3}, {"signal": "CANL", "a_pin": 5, "b_pin": 4}], "settings": []}
    cable = {"wires_answer": "choose_paper", "wires": None, "paper_outs": {"p25": out25, "p22": out22},
             "paper_choice": {"side": "b", "say": "Look at the version or the date of your own battery.", "papers": [
                 {"doc": "p25", "date": "April 2025", "can_h": 4, "can_l": 5, "page": 38},
                 {"doc": "p22", "date": "15 Feb 2022", "can_h": 3, "can_l": 4, "page": 20}]}}
    v = present.cable_view(cable, PAIR)
    assert v["kind"] == "choose_paper"
    assert v["heading"] == "Two manuals for this battery print other pins"
    assert v["question"] == "Look at the version or the date of your own battery."
    assert [o["label"] for o in v["options"]] == ["p25 manual, April 2025: CAN-H pin 4, CAN-L pin 5",
                                                  "p22 manual, 15 Feb 2022: CAN-H pin 3, CAN-L pin 4"]
    assert [(w["a"], w["b"]) for w in v["options"][1]["view"]["wires"]] == [(4, 3), (5, 4)]


def test_settings_keep_their_pair_note(monkeypatch):
    no_cut(monkeypatch)
    cable = {"wires_answer": "papers_silent", "a_port": None, "b_port": None, "wires": None, "manuals": {"a": "inv", "b": "bat"},
             "settings": [{"box": "inverter", "setting": "08 Lib", "doc": "inv", "page": 16, "for_this_pair": False,
                           "note": "It does not name this battery."}]}
    v = present.cable_view(cable, PAIR)
    assert v["settings"] == [{"setting": "08 Lib", "source": "inv manual, page 16", "for_this_pair": False,
                              "note": "It does not name this battery."}]


def test_the_plug_gets_short_labels_and_the_paper_keeps_the_printed_words(monkeypatch):
    no_cut(monkeypatch)
    lux = {"doc": "inv", "page": 9, "name": "Battery Communication",
           "pins": {1: "BAT 485 B", 3: "BAT CAN L", 4: "BAT CAN H", 7: "BAT Wake UP", 8: "GND-S", 5: "NC"}}
    cable = {"wires_answer": "map", "a_port": lux, "b_port": B, "settings": [], "witness": {"a": "text", "b": "text"},
             "wires": [{"signal": "CANH", "a_pin": 4, "b_pin": 4}, {"signal": "CANL", "a_pin": 3, "b_pin": 5}]}
    v = present.cable_view(cable, PAIR)
    assert v["a"]["pins"] == {"1": "485-B", "3": "CAN-L", "4": "CAN-H", "5": "NC", "7": "BAT Wa…", "8": "GND"}
    assert [4, "BAT CAN H"] in v["papers"][0]["rows"]


def test_unsure_shows_the_sentence_and_the_page(monkeypatch):
    no_cut(monkeypatch)
    cable = {"wires_answer": "unsure", "wires": None, "manuals": {"a": "inv", "b": "bat"},
             "unsure": {"side": "b", "doc": "bat", "page": 23, "how": "picture",
                        "text": "This paper prints its pins as a picture, and our two readings differ. Read it here:"}}
    v = present.cable_view(cable, PAIR)
    assert v["kind"] == "unsure"
    assert v["text"] == present.SAY_UNSURE  # plain words, not about our machine
    assert v["source"].endswith("page 23") and v["page"] == 23


# a pin name the paper does not print may never be on screen (example 2 showed "CAN" on Deye
# SE-G10.2 pin 6; the paper prints a dash there).

def test_a_pin_name_that_the_page_does_not_print_is_left_out(monkeypatch):
    no_cut(monkeypatch, all_printed=False)
    monkeypatch.setattr(present.docs, "search_texts", lambda doc: {21: "Pin No. 1 2 3 4 5 6 7 8 485-B 485-A CANH CANL 485 \u2014A \u2014"})
    port = {"doc": "bat", "page": 21, "name": "PCS", "pins": {"1": "485-B", "4": "CANH", "5": "CANL", "6": "CAN", "3": "-",
                                                               "7": "485-A"}}
    side = present._side(port, "b", {})
    assert side["pins"] == {"1": "485-B", "3": "-", "4": "CAN-H", "5": "CAN-L", "7": "485-A"}
    assert [r[0] for r in present._paper(port, "b", {4, 5})["rows"]] == [1, 3, 4, 5, 7]


def test_a_page_with_no_words_shows_no_pin_names(monkeypatch):
    no_cut(monkeypatch, all_printed=False)
    monkeypatch.setattr(present.docs, "search_texts", lambda doc: {})
    # a CAN-H or CAN-L pin is always named; every other name needs the page
    port = {"doc": "bat", "page": 21, "name": "PCS", "pins": {"4": "CANH", "2": "BMS 485A", "1": "NC"}}
    assert present._side(port, "b", {})["pins"] == {"4": "CAN-H"}
