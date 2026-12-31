"""The notes check. The second test gave a wrong yes: Pylontech Ver.2.38 page 4 prints
"GW-ES/ES-C10h"; page 8 says "h Not Compatible with Pelio-L and UF5000". A yes is shown only after a second,
small question with the row and ALL notes of that list, and a net in code sits under it."""
import json

import pytest

from engine import ask, docs, notes
from engine.client import FakeClient

PYL = "pylontech-2.38"


def need(d):
    if not docs.doc_path(d).exists():
        pytest.skip(f"{d} not on this machine")


def pair(inv_brand, inv_model, bat_model, bat_brand="Pylontech"):
    return {"id": "T", "inverter": {"brand": inv_brand, "model": inv_model}, "battery": {"brand": bat_brand, "model": bat_model}}


def reply(effect, mark=None, words=None, row=None):
    return json.dumps({"row": row, "row_marks": [mark] if mark else [], "effect": effect, "note_mark": mark,
                       "note_words": words, "reason": "test"})


def yes_answer(row, page=4):
    return {"verdict": "on_list", "evidence": [{"doc": PYL, "page": page, "quote": row, "checked": True}],
            "downgraded": [], "reason": "row found"}


# collecting the notes

def test_every_lettered_note_of_the_list_is_collected():
    need(PYL)
    ns = notes.collect_notes(PYL)
    h = [n for n in ns if n["mark"] == "h"]
    assert h and "Not Compatible with Pelio-L and UF5000" in h[0]["text"]
    d = [n for n in ns if n["mark"] == "d" and n["page"] == 8]
    assert d and "not compatible with SMA SI series" in d[0]["text"]
    assert any("Only Force-H3 and Powercube-M1C are compatible with Goodwe ET" in n["text"] for n in ns)


def test_a_mark_counts_only_for_the_notes_under_its_own_table():
    """Page 4 rows carry marks a to h of page 8. Page 3's note d ("Only Powercube X/H ... CE+T") is another table's."""
    need(PYL)
    c = FakeClient([reply("none", row="SMA SI 6.0-H On/off-gridd")])
    out = notes.notes_check(c, pair("SMA", "Sunny Island SI 6.0-H", "US3000C"), yes_answer("Sunny Island SI 6.0-H On/off-gridd"))
    assert out["verdict"] == "on_list"


# three cases; the fake model always says "no note touches this pair", so the code net decides

def test_goodwe_gw_es_with_pelio_l_is_not_compatible_even_when_the_model_misses_mark_h():
    need(PYL)
    c = FakeClient([reply("none", row="Goodwe GW-ES/ES-C10h CAN On-grid")])
    out = notes.notes_check(c, pair("GoodWe", "GW-ES", "Pelio-L"), yes_answer("Goodwe GW-ES/ES-C10h CAN On-grid Yes Yes"))
    assert out["verdict"] == "excluded"
    assert "Pelio-L" in out["note"]["text"]


def test_an_inverter_on_page_4_with_no_mark_h_and_pelio_l_is_still_a_yes():
    need(PYL)
    c = FakeClient([reply("none", row="GW-BP/SBP CAN On-grid Yes Yes")])
    out = notes.notes_check(c, pair("GoodWe", "GW-BP/SBP", "Pelio-L"), yes_answer("GW-BP/SBP CAN On-grid Yes Yes"))
    assert out["verdict"] == "on_list"


def test_sma_si_6_0_h_with_force_l2_is_not_compatible():
    need(PYL)
    c = FakeClient([reply("none", row="SI 6.0-H")])
    out = notes.notes_check(c, pair("SMA Solar Technology AG", "Sunny Island SI 6.0-H", "Force L2"), yes_answer("SI 6.0-H"))
    assert out["verdict"] == "excluded"


def test_an_only_note_forbids_a_battery_it_does_not_name():
    need(PYL)
    p = pair("GoodWe", "ET 15KW", "Force-H2")
    out = notes.notes_check(FakeClient([reply("none", row="ET 15~30KW")]), p, yes_answer("Goodwe ET 15~30KW", page=3))
    assert out["verdict"] == "excluded"
    p = pair("GoodWe", "ET 15KW", "Force-H3")
    out = notes.notes_check(FakeClient([reply("none", row="ET 15~30KW")]), p, yes_answer("Goodwe ET 15~30KW", page=3))
    assert out["verdict"] == "on_list"


# what the second question can say

def test_a_note_that_limits_the_pair_gives_a_yes_with_the_note_words():
    need(PYL)
    words = "it is requried to have a Victron MPPT or other compatible PV"
    c = FakeClient([reply("limits", mark="a", words=words, row="Multiplus 48V (via Venus OS)")])
    out = notes.notes_check(c, pair("Victron Energy", "MultiPlus 48V", "US3000C"), yes_answer("Multiplus 48V (via Venus OS) CAN"))
    assert out["verdict"] == "on_list"
    assert words in out["condition"]


def test_a_note_the_model_forbids_with_gives_not_compatible():
    need(PYL)
    c = FakeClient([reply("forbids", mark="h", words="Not Compatible with Pelio-L and UF5000", row="GW-ES/ES-C10h")])
    out = notes.notes_check(c, pair("GoodWe", "GW-ES", "UF5000"), yes_answer("GW-ES/ES-C10h"))
    assert out["verdict"] == "excluded"


def test_an_unclear_answer_is_a_refusal():
    need(PYL)
    out = notes.notes_check(FakeClient([reply("unclear")]), pair("GoodWe", "GW-BP/SBP", "US3000C"), yes_answer("GW-BP/SBP"))
    assert out["verdict"] == "papers_silent"


def test_note_words_that_are_not_in_the_notes_are_a_refusal():
    need(PYL)
    c = FakeClient([reply("limits", mark="a", words="needs firmware 9.99 or higher", row="GW-BP/SBP")])
    out = notes.notes_check(c, pair("GoodWe", "GW-BP/SBP", "US3000C"), yes_answer("GW-BP/SBP"))
    assert out["verdict"] == "papers_silent"


def test_an_unreadable_reply_is_a_refusal():
    need(PYL)
    out = notes.notes_check(FakeClient(["not json"]), pair("GoodWe", "GW-BP/SBP", "US3000C"), yes_answer("GW-BP/SBP"))
    assert out["verdict"] == "papers_silent"


# check_list runs the notes check on every yes

def test_check_list_turns_the_p49_yes_into_not_compatible():
    need(PYL)
    first = json.dumps({"verdict": "on_list", "evidence": [{"doc": PYL, "page": 4, "quote": "Goodwe GW-ES/ES-C10h CAN On-grid Yes Yes"}],
                        "setting": None, "link": "CAN", "reason": "row"})
    c = FakeClient([first] * 8 + [reply("none", row="GW-ES/ES-C10h")])
    out = ask.check_list(c, pair("GoodWe", "GW-ES", "Pelio-L"), [PYL])
    assert out["verdict"] == "excluded"


# the whole text layer, fewer pages, and the merge

def test_the_whole_text_layer_goes_with_the_picture():
    need("dyness-2026-07-15")
    u = ask._page_unit("dyness-2026-07-15", 1, docs.page_texts("dyness-2026-07-15"))
    assert any("SUN-5/6/8/10/12K-SG04LP3-EU" in x.get("text", "") for x in u["parts"])


def test_a_page_that_names_neither_the_inverter_brand_nor_the_battery_is_left_out():
    need(PYL)
    keep = ask.pages_to_send(PYL, pair("Easun Power", "any Easun Power inverter", "US3000C"))
    assert 1 not in keep["pages"]          # high voltage pages, no US3000C, no Easun, no notes
    assert 4 in keep["pages"]              # US3000C is printed there
    assert 8 in keep["pages"]              # notes always go
    assert keep["inverter_pages"] == 0     # the code's own proof: Easun is on 0 pages of this list


def test_one_list_says_yes_and_another_does_not_know_the_pair_the_yes_wins():
    yes = {"verdict": "on_list", "evidence": [{"doc": "x", "page": 1, "quote": "q", "checked": True}], "downgraded": []}
    no = {"verdict": "not_on_list", "evidence": [], "downgraded": []}
    assert ask.merge_verdicts([no, yes])["verdict"] == "on_list"


def test_the_estimate_is_back_to_five_cents():
    from engine import serve
    assert serve.ESTIMATE_PER_ANSWER == 0.045  # worst case of auto thinking plus 10%


def test_a_general_numbered_note_does_not_change_the_yes_and_is_not_shown():
    need("deye-0002")
    ans = {"verdict": "on_list", "evidence": [{"doc": "deye-0002", "page": 1, "quote": "Victron", "checked": True}], "downgraded": []}
    c = FakeClient([reply("none", row="Victron")])
    out = notes.notes_check(c, pair("Victron Energy", "MultiPlus-II 48/5000", "SE-G5.1 Pro-B", "Deye"), ans)
    assert out["verdict"] == "on_list" and not out.get("condition")
    assert "also_says" not in out
    assert len(c.calls) == 0  # general notes never go to the model: P04 and P05 of the replay were refused for them


# the scope of a note (page 1 of Pylontech Ver.2.38: marks sit on the brand cell, notes name their own models)

def test_goodwe_et_10k_is_outside_note_e_so_force_h2_stays_a_yes():
    need(PYL)
    c = FakeClient([reply("none", row="Goodwe e ET 5-10")])
    out = notes.notes_check(c, pair("GoodWe", "GW10K-ET", "Force-H2"), yes_answer("Goodwe e ET 5-10", page=1))
    assert out["verdict"] == "on_list"


def test_goodwe_et_20k_is_inside_note_e_so_force_h2_is_not_compatible():
    need(PYL)
    c = FakeClient([reply("none", row="Goodwe e ET 15-30")])
    out = notes.notes_check(c, pair("GoodWe", "GW20K-ET", "Force-H2"), yes_answer("Goodwe e ET 15-30", page=1))
    assert out["verdict"] == "excluded"


def test_the_second_sentence_of_note_b_is_for_sunny_island_x_not_for_sunny_boy_storage():
    need(PYL)
    sbs = pair("SMA", "Sunny Boy Storage 6.0", "Force-H2-V2")
    out = notes.notes_check(FakeClient([reply("none", row="SMA b SBS6.0-10")]), sbs, yes_answer("SMA b Solar Technology AG SBS 3.7-10 - SBS6.0-10", page=1))
    assert out["verdict"] == "on_list"
    sbs = pair("SMA", "Sunny Boy Storage 6.0", "Force-H2")
    out = notes.notes_check(FakeClient([reply("none", row="SMA b SBS6.0-10")]), sbs, yes_answer("SMA b Solar Technology AG SBS 3.7-10 - SBS6.0-10", page=1))
    assert out["verdict"] == "excluded"
