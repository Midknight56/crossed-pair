"""Step 5: the pin question runs after the row step, and also when no list names the
pair. Then the answer says first "No list we have names this pair." No paid call: the model is a fake."""
import json

import pytest

from engine import cable, confirm, docs
from engine import serve as serve_mod
from engine.serve import Server
from tests.test_confirm import ROW_A, Clock, finder


@pytest.fixture(autouse=True)
def _no_witness_on_made_up_papers(monkeypatch):
    """These tests use made-up papers with no file; the second witness has its own tests (tests/test_witness.py)."""
    from engine import witness
    monkeypatch.setattr(witness, "check", lambda client, out: out)


P03 = {"id": "P03", "inverter": {"brand": "Victron Energy", "model": "MultiPlus-II 48/5000"},
       "battery": {"brand": "Deye", "model": "SE-G5.1 Pro-B"}}
FELICITY_DEYE = {"id": "P00", "inverter": {"brand": "Felicity Solar", "model": "IVEM5048-LV"},
         "battery": {"brand": "Deye", "model": "SE-G10.2"}}
NOBODY = {"id": "X", "inverter": {"brand": "Easun", "model": "ISolar SMG II 5.5KW"},
          "battery": {"brand": "Pylontech", "model": "US5000"}}


def need(*ids):
    """The makers' papers are not in git (they are other people's documents). In a fresh copy these tests skip."""
    for i in ids:
        if not (docs.RAW / docs.FILES[i]).exists():
            pytest.skip(f"the maker's paper {i} is not in data/raw; fetch it with: python tools/fetch_papers.py")


def need_lists(pair):
    from tools.first_test import lists_for
    need(*lists_for(pair))


def test_the_manuals_we_hold_are_found_by_the_model_names():
    assert cable.manuals_for(P03) == {"a": "victron-ve-can-bms-cable", "b": "deye-se-g5.1-pro-b"}
    assert cable.manuals_for(FELICITY_DEYE) == {"a": "felicity-ivem-lv", "b": "deye-se-g10.2"}
    m = cable.manuals_for(NOBODY)
    assert m["a"] is None


def test_a_missing_manual_means_no_call_and_a_reason():
    class Boom:
        def chat(self, *a, **k):
            raise AssertionError("no call may be made")
    out = cable.read_cable(Boom(), NOBODY)
    assert out["wires_answer"] == "papers_silent" and out["calls"] == []
    assert "Easun ISolar SMG II 5.5KW" in out["reason"]


def test_read_cable_sends_both_manuals(monkeypatch):
    need("victron-ve-can-bms-cable", "deye-se-g5.1-pro-b")
    seen = {}

    def fake_read_wiring(client, pair, a_doc, a_pages, b_doc, b_pages, link=None):
        seen.update(a=a_doc, b=b_doc, link=link)
        return {"wires_answer": "map", "wires": [{"a_pin": 7, "b_pin": 4}], "calls": [{"dollars": 0.008}],
                "left_out": [], "downgraded": []}
    monkeypatch.setattr(cable, "read_wiring", fake_read_wiring)
    out = cable.read_cable(object(), P03, link="CAN")
    assert seen == {"a": "victron-ve-can-bms-cable", "b": "deye-se-g5.1-pro-b", "link": "CAN"}
    assert out["wires_answer"] == "map"


def test_the_confirmed_answer_carries_the_cable(monkeypatch):
    need_lists(P03)
    monkeypatch.setattr(confirm, "read_cable", lambda client, pair, link=None: {"wires_answer": "map", "calls":
                                                                                [{"dollars": 0.008}]})
    monkeypatch.setattr(confirm.notes_mod, "notes_check", lambda client, pair, out: out)
    from tools.first_test import lists_for
    found = confirm.find_rows(P03, lists_for(P03))
    ref = next(r for r in found["rows"] if r["can_confirm"])["ref"]
    out = confirm.answer_confirmed(object(), P03, lists_for(P03), ref)
    assert out["cable"]["wires_answer"] == "map"
    assert {"dollars": 0.008} in out["calls"]


def test_no_list_answer_says_so_first_and_carries_the_cable(monkeypatch):
    monkeypatch.setattr(confirm, "read_cable", lambda client, pair, link=None: {"wires_answer": "papers_silent",
                                                                                "calls": []})
    out = confirm.answer_no_list(object(), FELICITY_DEYE, ["deye-0133"])
    assert out["verdict"] == "no_list" and out["text"] == "No list we have names this pair."
    assert out["cable"]["wires_answer"] == "papers_silent"


def server(tmp_path, rows, confirm_fn):
    return Server(tmp_path / "spend.jsonl", saved_runs={}, live_fn=None, clock=Clock(), judge_code=None,
                  public_first_day=None, public_last_day=None, find_rows=finder(rows), confirm_fn=confirm_fn)


def test_server_runs_the_cable_question_when_no_list_names_the_pair(tmp_path):
    calls = []

    def confirm_fn(pair, row):
        calls.append(row)
        return {"verdict": "no_list"}, 0.006
    srv = server(tmp_path, [], confirm_fn)
    first = srv.answer("v", NOBODY)
    # we hold no manual for this Easun, so the page offers no "See what the two manuals say" (found by a new user);
    # the server still answers the cable question when it is sent
    assert first["state"] == "not_found" and first.get("cable_question") is False
    out = srv.answer("v", NOBODY, confirm={"answer": "cable"})
    assert out["mode"] == "live" and out["state"] == "answer" and calls == [None]
    assert srv.ledger.spent_total() == pytest.approx(0.006)


def test_the_cable_question_also_runs_after_the_person_said_no_to_every_row(tmp_path):
    calls = []
    srv = server(tmp_path, [ROW_A], lambda p, r: (calls.append(r), ({"verdict": "no_list"}, 0.0))[1])
    out = srv.answer("v", NOBODY, confirm={"answer": "cable", "refused": [ROW_A["ref"]]})
    assert out["state"] == "answer" and calls == [None]


def test_the_cable_question_is_refused_while_a_good_row_is_still_offered(tmp_path):
    srv = server(tmp_path, [ROW_A], lambda p, r: ({}, 0.0))
    out = srv.answer("v", NOBODY, confirm={"answer": "cable"})
    assert out["state"] == "bad_confirm"


# SAFETY: a note that names the battery as not compatible stops the cable
# question. No call, no plug, no pins, no settings.

def test_a_not_compatible_row_stops_the_cable_question(monkeypatch):
    def boom(client, pair, link=None):
        raise AssertionError("no cable question for a pair the maker rules out")
    monkeypatch.setattr(confirm, "read_cable", boom)
    from tools.first_test import lists_for
    pair = {"id": "N", "inverter": {"brand": "GoodWe", "model": "GW-ES"}, "battery": {"brand": "Pylontech",
                                                                                    "model": "UF5000"}}
    need_lists(pair)
    found = confirm.find_rows(pair, lists_for(pair))
    ref = next(r for r in found["rows"] if r["can_confirm"])["ref"]
    out = confirm.answer_confirmed(object(), pair, lists_for(pair), ref)
    assert out["note"]["text"] == "Not Compatible with Pelio-L and UF5000."
    assert out["cable"] == {"wires_answer": "not_drawn", "wires": None, "calls": [],
                            "reason": "We draw no cable for this pair. The maker says it does not fit."}
    assert out["setting"] is None and out["calls"] == []


# A setting is the pair's setting only when the row names the pair, or the
# manual's page names the other box (model or brand). Every other printed setting says "It does not name this
# battery." Felicity and Deye: Felicity page 16 prints 08 "Lib" for the battery whose cable comes in its box; the
# pair runs on "PYL" in his house, which that manual does not print.

def wiring_with_setting(doc, page, box="inverter"):
    def fake(client, pair, a_doc, a_pages, b_doc, b_pages, link=None, hint=None):
        return {"wires_answer": "papers_silent", "wires": None, "calls": [], "left_out": [], "downgraded": [],
                "settings": [{"box": box, "setting": "Battery type Lib in LCD setting No. 08", "doc": doc,
                              "page": page}]}
    return fake


def test_a_manual_setting_that_does_not_name_the_battery_is_not_the_pairs_setting(monkeypatch):
    need("felicity-ivem-lv")
    monkeypatch.setattr(cable, "read_wiring", wiring_with_setting("felicity-ivem-lv", 16))
    out = cable.read_cable(object(), FELICITY_DEYE)
    s = out["settings"][0]
    assert s["for_this_pair"] is False and s["note"] == "It does not name this battery."


def test_a_manual_setting_on_a_page_that_names_the_battery_brand_is_kept(monkeypatch):
    monkeypatch.setattr(cable, "read_wiring", wiring_with_setting("felicity-ivem-lv", 16))
    monkeypatch.setattr(cable, "page_texts", lambda doc: {16: "Set 08 to PYL for Deye batteries"})
    s = cable.read_cable(object(), FELICITY_DEYE)["settings"][0]
    assert s["for_this_pair"] is True and "note" not in s


def test_a_battery_manual_setting_must_name_the_inverter(monkeypatch):
    need("felicity-ivem-lv")  # the code reads the inverter's own paper for its printed labels
    monkeypatch.setattr(cable, "read_wiring", wiring_with_setting("deye-se-g10.2", 21, box="battery"))
    monkeypatch.setattr(cable, "page_texts", lambda doc: {21: "DIP switch 1 on"})
    s = cable.read_cable(object(), FELICITY_DEYE)["settings"][0]
    assert s["for_this_pair"] is False and s["note"] == "It does not name this inverter."


def test_the_no_list_answer_says_a_cable_is_not_a_promise(monkeypatch):
    monkeypatch.setattr(confirm, "read_cable", lambda client, pair, link=None: {"wires_answer": "papers_silent",
                                                                                "calls": []})
    out = confirm.answer_no_list(object(), FELICITY_DEYE, ["deye-0133"])
    assert out["caveat"] == "No maker says that these two will talk. The cable is only the first step."
