"""The proof in code. The AI alone can never say yes; the code alone can say no.
A yes stands only when the code finds, in the list's own text layer: the row that names the inverter, the
battery's own cell in that row with a value that is not a "no" sign, and no note that forbids the pair."""
import json

import pytest

from engine import ask, docs, proof
from engine.client import FakeClient

PYL, HVB, LVS = "pylontech-2.38", "byd-hvb-1.6", "byd-lvs-1.11"


def need(*ds):
    for d in ds:
        if not docs.doc_path(d).exists():
            pytest.skip(f"{d} not on this machine")


def pair(ib, im, bb, bm):
    return {"id": "T", "inverter": {"brand": ib, "model": im}, "battery": {"brand": bb, "model": bm}}


def prove(p, lid):
    return proof.prove(p, [lid])


# the third test's wrong yes and its column names

def test_p80_the_hvb_cell_prints_a_slash_so_the_code_says_no_by_itself():
    need(HVB)
    r = prove(pair("Fronius", "Symo GEN24 10.0 Plus", "BYD", "Battery-Box Premium HVB"), HVB)
    assert r["kind"] == "no"
    assert r["cell"] == "/"
    assert r["page"] == 2


def test_column_names_on_page_1_carry_over_to_the_table_on_page_2():
    need(HVB)
    r = prove(pair("Fronius", "Verto 20.0 Plus", "BYD", "Battery-Box Premium HVM+"), HVB)
    assert r["kind"] == "yes" and r["page"] == 2 and r["cell"] == "4-8"


def test_kostal_plenticore_g3_with_hvm_plus_has_its_own_cell():
    need(HVB)
    r = prove(pair("Kostal", "Plenticore G3 10", "BYD", "Battery-Box Premium HVM+"), HVB)
    assert r["kind"] == "yes" and r["page"] == 1 and r["cell"] == "3-8"


# rows, ranges and series

def test_goodwe_et_10k_is_in_the_row_et_5_10_and_note_e_does_not_touch_it():
    need(PYL)
    r = prove(pair("GoodWe", "GW10K-ET", "Pylontech", "Force-H2"), PYL)
    assert r["kind"] == "yes" and r["page"] == 1


def test_goodwe_et_20k_is_in_the_row_et_15_30_and_note_e_forbids_force_h2():
    need(PYL)
    r = prove(pair("GoodWe", "GW20K-ET", "Pylontech", "Force-H2"), PYL)
    assert r["kind"] == "no" and r["note"] and "Goodwe ET" in r["note"]["text"]


def test_sunny_boy_storage_note_b_forbids_powercube_and_allows_force_h2_v2():
    need(PYL)
    assert prove(pair("SMA", "Sunny Boy Storage 5.0", "Pylontech", "Powercube-H2"), PYL)["kind"] == "no"
    assert prove(pair("SMA", "Sunny Boy Storage 3.7", "Pylontech", "Force-H2-V2"), PYL)["kind"] == "yes"


def test_a_range_of_sizes_covers_the_model_inside_it():
    need(PYL)
    r = prove(pair("Growatt", "SPF 5000 HVM-48", "Pylontech", "US3000C"), PYL)
    assert r["kind"] == "yes" and r["page"] == 6


def test_a_near_name_is_not_the_row_spf_5000_es_plus_is_not_spf_5000_es():
    need(PYL)
    assert prove(pair("Growatt", "SPF 5000 ES Plus", "Pylontech", "US5000"), PYL)["kind"] == "none"
    assert prove(pair("Growatt", "SPF 5000 ES", "Pylontech", "US5000"), PYL)["kind"] == "yes"


def test_force_h2_is_not_named_by_a_cell_that_lists_only_force_h2_v2():
    assert proof.cell_names_battery("Force H1/H2-V2\nForce-H3", "Force-H2") is False
    assert proof.cell_names_battery("Force H1/H2\nForce H1/H2-V2", "Force-H2") is True
    assert proof.cell_names_battery("US2000 US3000C Force-L1/L2 Pelio-L", "Force L2") is True


def test_sunny_island_si_8_0_h_with_force_l1_is_forbidden_by_note_d_of_page_8():
    need(PYL)
    r = prove(pair("SMA", "Sunny Island SI 8.0-H", "Pylontech", "Force L1"), PYL)
    assert r["kind"] == "no" and r["note"]["page"] == 8


# lists at brand level, lists of batteries, lists turned on their side

def test_deye_0002_a_brand_row_and_the_title_battery_give_a_yes_with_the_printed_setting():
    need("deye-0002")
    r = prove(pair("Victron Energy", "MultiPlus-II 48/5000", "Deye", "SE-G5.1 Pro-B"), "deye-0002")
    assert r["kind"] == "yes" and r["setting"] == "Battery Setup: 0"


def test_deye_0002_names_a_battery_in_the_title_only_by_its_whole_name():
    need("deye-0002")
    assert prove(pair("Victron Energy", "MultiPlus-II 48/5000", "Deye", "SE-G5.1 Pro-C"), "deye-0002")["kind"] == "none"


def test_deye_0133_the_title_names_the_inverter_and_a_row_names_the_battery():
    need("deye-0133")
    r = prove(pair("Deye", "SUN-5K-SG04LP1-EU", "Pylontech", "US3000C"), "deye-0133")
    assert r["kind"] == "yes" and r["setting"] == "Inverter Setup: 00"


def test_dyness_2026_the_battery_has_its_own_column():
    need("dyness-2026-07-15")
    r = prove(pair("Solis", "S6-EH1P6K-L-EU", "Dyness", "PowerBrick"), "dyness-2026-07-15")
    assert r["kind"] == "yes" and r["cell"] == "√"


def test_dyness_2024_the_inverter_has_its_own_column():
    need("dyness-2024-02-22")
    r = prove(pair("Growatt", "SPF 5000 ES", "Dyness", "A48100"), "dyness-2024-02-22")
    assert r["kind"] == "yes" and r["page"] == 7


def test_byd_lvs_a_module_count_is_a_yes_but_never_a_setting():
    need(LVS)
    r = prove(pair("Hoymiles", "HYS-5.0LV-EUG1", "BYD", "Battery-Box Premium LVS"), LVS)
    assert r["kind"] == "yes" and r["setting"] is None
    assert prove(pair("Felicity", "IVEM5048-LV", "BYD", "Battery-Box Premium LVS"), LVS)["kind"] == "none"


# the gate in check_list

def _yes(doc, page, quote, setting=None):
    return json.dumps({"verdict": "on_list", "evidence": [{"doc": doc, "page": page, "quote": quote}],
                       "setting": setting, "link": None, "reason": "row found"})


def test_check_list_the_code_says_no_to_p80_whatever_the_reader_says():
    need(HVB)
    p = pair("Fronius", "Symo GEN24 10.0 Plus", "BYD", "Battery-Box Premium HVB")
    out = ask.check_list(FakeClient([_yes(HVB, 2, "Symo GEN24 Plus")]), p, [HVB])
    assert out["verdict"] == "excluded"
    assert "/" in out["reason"]


def test_check_list_a_yes_with_no_proof_in_code_is_cannot_tell_read_page_n():
    need(PYL)
    p = pair("Growatt", "SPF 5000 ES Plus", "Pylontech", "US5000")
    out = ask.check_list(FakeClient([_yes(PYL, 6, "SPF 5000 ES")]), p, [PYL])
    assert out["verdict"] == "papers_silent"
    assert "no proof" in out["reason"] and "page 6" in out["reason"]


def test_check_list_the_setting_comes_from_the_setting_column_not_from_the_reader():
    need(LVS)
    p = pair("Hoymiles", "HYS-5.0LV-EUG1", "BYD", "Battery-Box Premium LVS")
    out = ask.check_list(FakeClient([_yes(LVS, 2, "HYS-(3.0-6.0)LV-EUG1", setting="LVS Module ≥1")]), p, [LVS])
    assert out["verdict"] == "on_list" and out["setting"] is None


def test_check_list_a_cut_reply_says_cut():
    need(PYL)
    p = pair("Kostal", "PLENTICORE plus G2 10", "Pylontech", "Powercube-X2")
    out = ask.check_list(FakeClient([{"text": "", "cut": True}]), p, [PYL], thinking="on")
    assert "cut" in out["reason"]
    assert out["verdict"] == "excluded"  # the code finds row and note c by itself


# the pages

def test_the_page_with_the_column_names_goes_with_the_page_that_continues_its_table():
    need(HVB)
    pick = ask.pages_to_send(HVB, pair("Fronius", "Symo GEN24 10.0 Plus", "BYD", "Battery-Box Premium HVB"))
    assert 1 in pick["pages"]


def test_a_notes_page_goes_only_with_its_own_table():
    need(PYL)
    pick = ask.pages_to_send(PYL, pair("Kostal", "PLENTICORE plus G2 10", "Pylontech", "Powercube-X2"))
    assert 8 not in pick["pages"] and 3 in pick["pages"]


# part B: thinking off first, thinking on only when the code finds no proof for the answer

OFF = {"chat_template_kwargs": {"enable_thinking": False}}


def test_auto_asks_with_thinking_off_and_stops_when_the_code_agrees():
    need(PYL)
    p = pair("Kostal", "PLENTICORE plus G2 10", "Pylontech", "Powercube-X2")
    no = json.dumps({"verdict": "excluded", "evidence": [{"doc": PYL, "page": 3, "quote": "Only Force-H1-V2 and Force-H2-V2, Force-H3 are compatible with Kostal PLENTICORE series inverter mentioned in the list above."}], "reason": "note c"})
    c = FakeClient([no])
    out = ask.check_list(c, p, [PYL])
    assert out["verdict"] == "excluded" and len(c.calls) == 1
    assert c.kws[0].get("extra") == OFF


def test_auto_asks_again_with_thinking_on_when_the_quick_no_meets_a_proof_of_yes():
    """P63 of 25 Dec 2026: thinking off read note e (ET 15 to 50 kW) onto GW10K-ET and said no."""
    need(PYL)
    p = pair("GoodWe", "GW10K-ET", "Pylontech", "Force-H2")
    quick_no = json.dumps({"verdict": "excluded", "evidence": [{"doc": PYL, "page": 3, "quote": "Only Force-H3 and Powercube-M1C are compatible with Goodwe ET 15~30KW/40KW/50KW."}], "reason": "note e"})
    slow_yes = _yes(PYL, 1, "ET 5-10")
    notes_none = json.dumps({"row": "Goodwe ET 5-10", "row_marks": ["e"], "effect": "none", "note_mark": None, "note_words": None, "reason": "note e is for ET 15 to 50 kW"})
    c = FakeClient([quick_no, slow_yes, notes_none])
    out = ask.check_list(c, p, [PYL])
    assert out["verdict"] == "on_list"
    assert c.kws[0].get("extra") == OFF and c.kws[1].get("extra") is None
    assert "thinking on" in out["asked_again"]


def test_auto_asks_again_when_the_quick_reply_is_cut():
    need(PYL)
    p = pair("Kostal", "PLENTICORE plus G2 10", "Pylontech", "Force-H3")
    notes_none = json.dumps({"row": "KOSTAL c PLENTICORE plus G2", "row_marks": ["c"], "effect": "none", "note_mark": None, "note_words": None, "reason": "note c allows Force-H3"})
    c = FakeClient([{"text": "", "cut": True}, _yes(PYL, 1, "PLENTICORE plus G2"), notes_none])
    out = ask.check_list(c, p, [PYL])
    assert out["verdict"] == "on_list" and len(c.calls) == 3
