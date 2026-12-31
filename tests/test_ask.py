"""The two questions, run on a fake model client. No network."""
import json

import pytest

from engine import docs
from engine.ask import VISION_MODEL, check_list, read_wiring
from engine.client import CostMeter, FakeClient

PAIR = {"id": "P01", "inverter": {"brand": "Deye", "model": "SUN-5K-SG04LP1-EU"},
        "battery": {"brand": "Pylontech", "model": "US3000C"}}


def need(*doc_ids):
    for d in doc_ids:
        if not docs.doc_path(d).exists():
            pytest.skip(f"{d} not on this machine")


def images_in(message_content):
    return [p for p in message_content if p.get("type") == "image_url"]


def test_check_list_sends_the_pages_that_name_the_pair_and_keeps_a_true_yes():
    need("deye-0133")
    reply = json.dumps({"verdict": "on_list", "evidence": [{"doc": "deye-0133", "page": 3, "quote": "PYLON US3000C"}],
                        "setting": "00", "link": "CAN", "reason": "row PYLON"})
    notes_none = json.dumps({"row": "PYLON US3000C", "row_marks": [], "effect": "none", "note_mark": None,
                             "note_words": None, "reason": "no note names this pair"})
    c = FakeClient([reply, notes_none], meter=CostMeter({}))
    out = check_list(c, PAIR, ["deye-0133"])
    model, messages = c.calls[0]
    assert model == VISION_MODEL
    assert out["pages_sent"]["deye-0133"] == [1, 3, 10]  # the inverter's model, the battery, the notes
    assert len(c.calls) == 1   # the list call; this list has only general notes, so no notes call
    assert "also_says" not in out  # general numbered notes are not shown
    assert out["verdict"] == "on_list"
    assert out["calls"][0]["model"] == VISION_MODEL


def test_check_list_turns_an_invented_quote_into_a_refusal():
    need("deye-0133")
    reply = json.dumps({"verdict": "on_list", "evidence": [{"doc": "deye-0133", "page": 3, "quote": "FELICITY FLA48100"}]})
    silent = json.dumps({"verdict": "not_on_list", "evidence": [], "reason": "not on these pages"})
    out = check_list(FakeClient([reply, silent]), {**PAIR, "battery": {"brand": "Felicity", "model": "FLA48100"}}, ["deye-0133"], thinking="on")
    assert out["verdict"] == "papers_silent"


def test_check_list_with_unreadable_reply_is_a_refusal():
    need("deye-0133")
    out = check_list(FakeClient(["I think so", "I think so"]), PAIR, ["deye-0133"])  # 10 pages = 2 calls at 8
    assert out["verdict"] == "papers_silent"


def test_read_wiring_sends_both_manuals_pages_and_validates():
    need("deye-sun-3-6k-sg04lp1-eu-2024", "pylontech-us3000c-ul")
    reply = json.dumps({
        "a_port": {"doc": "deye-sun-3-6k-sg04lp1-eu-2024", "page": 53, "name": "BMS",
                   "pins": {"1": "485_B", "2": "485_A", "3": "GND_485", "4": "CAN-H", "5": "CAN-L", "6": "GND_485", "7": "485_A", "8": "485_B"}},
        "b_port": {"doc": "pylontech-us3000c-ul", "page": 19, "name": "CAN",
                   "pins": {"4": "CAN-H", "5": "CAN-L", "6": "CAN-GND"}},
        "wires_answer": "map",
        "wires": [{"signal": "CAN-H", "a_pin": 4, "b_pin": 4}, {"signal": "CAN-L", "a_pin": 5, "b_pin": 5}],
        "must_not": [], "settings": [], "notes": ""})
    c = FakeClient([reply])
    out = read_wiring(c, PAIR, "deye-sun-3-6k-sg04lp1-eu-2024", [53, 37], "pylontech-us3000c-ul", [19, 17])
    assert len(images_in(c.calls[0][1][-1]["content"])) == 4
    assert out["wires_answer"] == "map"
