"""Found by a new user (words against what the screen shows). The server side: the not found words, the cable
button, the source of a web page, the question for the maker."""
import json
from pathlib import Path

from engine import present
from engine.serve import Server
from tools import dev_server

ROOT = Path(__file__).resolve().parents[1]


def pair(ib, im, bb, bm):
    return {"id": "web", "inverter": {"brand": ib, "model": im}, "battery": {"brand": bb, "model": bm}}


def server():
    return dev_server.make_server()


VD = pair("Victron", "MultiPlus-II 48/5000", "Deye", "SE-G5.1 Pro-B")


def test_after_no_the_words_say_you_said_no():  # item 2
    s = server()
    row = next(x for x in s.answer("t", VD)["rows"] if x.get("can_confirm"))
    out = s.answer("t", VD, confirm={"ref": row["ref"], "answer": "no", "refused": []})
    assert out["text"] == "You said that this row is not yours."


def test_a_brand_the_list_names_with_another_model():  # item 3
    out = server().answer("t", pair("Victron", "Banana 9", "Deye", "SE-G5.1 Pro-B"))
    assert out["text"] == "We found Victron on one of these lists, but not your model."


def test_two_lists_are_these_lists():  # item 4
    out = server().answer("t", pair("Felicity", "IVEM5048-LV", "Deye", "SE-G10.2"))
    assert len(out["pages"]) == 2 and out["text"] == "We did not find your inverter on these lists."


def test_no_cable_button_without_a_manual_for_each_box():  # item 6
    s = server()
    assert s.answer("t", pair("Acme", "X", "Zorg", "y"))["cable_question"] is False
    assert s.answer("t", pair("Victron", "Banana 9", "Deye", "SE-G5.1 Pro-B"))["cable_question"] is False
    assert s.answer("t", pair("Felicity", "IVEM5048-LV", "Deye", "SE-G10.2"))["cable_question"] is True


def test_a_web_page_source_says_web_page():  # item 7
    assert present.at("victron-ve-can-bms-cable", 1) == ", web page (page 1 of our printed copy)"
    assert present.at("deye-se-g5.1-pro-b", 10) == ", page 10"
    text = (ROOT / "app" / "examples" / "victron-deye.json").read_text(encoding="utf-8")
    assert "printed copy, page" not in text and "web page (page 1 of our printed copy)" in text


def test_the_question_for_the_maker_greets_and_names_the_battery():  # item 8
    d = json.loads((ROOT / "app" / "examples" / "felicity-deye.json").read_text(encoding="utf-8"))
    line = json.dumps(d)
    assert "Hello. I want to join my IVEM5048-LV to a Deye SE-G10.2 battery with a data cable." in line
    assert "so I can make that cable" in line


def test_the_drawing_names_its_manual_with_a_link():  # items 11 and 7: the line above each plug of the drawing
    def side(name, k):
        d = json.loads((ROOT / "app" / "examples" / name).read_text(encoding="utf-8"))
        return (d.get("answer") or d)["cable_view"][k]
    fel = side("felicity-deye.json", "a")
    assert fel["link"].startswith("https://") and fel["source"].startswith("Felicity Solar IVEM-LV series manual")
    vic = side("victron-deye.json", "a")
    assert vic["source"].endswith("web page (page 2 of our printed copy)") and vic["link"].startswith("https://")
