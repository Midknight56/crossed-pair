"""The second witness: a pin carries a wire only when a second reading gives the same pin
for the same label. Rows C5 and C6 of the cable test moved every label one cell; this is the net for that."""
import json

import pytest

from engine import witness
from engine.client import FakeClient


def w(x0, y0, text, block=0, line=0, width=None):
    width = width or 6 * len(text)
    return (x0, y0, x0 + width, y0 + 10, text, block, line, 0)


# A vertical table (Sol-Ark p15): the pin number on the left, the label on the right, one row each.
VERTICAL = [w(69, 82, "1", line=1), w(258, 82, "RS485B", line=1), w(69, 127, "4", line=4), w(258, 127, "CAN", line=4),
            w(282, 127, "Hi", line=4), w(69, 142, "5", line=5), w(258, 142, "CAN", line=5), w(282, 142, "Lo", line=5)]

# A table printed from pin 8 down to pin 1 (WeCo p23 as text): numbers in one row, labels under them by column.
REVERSED = [w(100, 500, "Pin", line=1)] + [w(150 + 40 * k, 500, str(8 - k), line=1) for k in range(8)] + \
           [w(100, 520, "Definition", line=2), w(150 + 40 * 5, 520, "GND", line=2), w(150 + 40 * 6 - 4, 520, "CAN L", line=2),
            w(150 + 40 * 7 - 4, 520, "CAN H", line=2)]


def test_a_vertical_text_table_witnesses_its_pins():
    found = witness.text_pins(VERTICAL)
    assert found["CANH"] == {4} and found["CANL"] == {5}


def test_a_reversed_text_table_witnesses_by_column():
    found = witness.text_pins(REVERSED)
    assert found["CANH"] == {1} and found["CANL"] == {2}


def test_the_verdict_of_two_readings():
    found = {"CANH": {1}, "CANL": {2}}
    assert witness.agree(found, 1, 2) == "same"
    assert witness.agree(found, 2, 3) == "differ"  # the C5 and C6 fault
    assert witness.agree({"CANH": set(), "CANL": set()}, 1, 2) == "none"


def test_cells_copied_from_a_picture_are_joined_by_code():
    rows = [["Pin", "8", "7", "6", "5", "4", "3", "2", "1"], ["Definition", "", "", "", "", "", "GND", "CAN L", "CAN H"]]
    assert witness.join_cells(rows) == {"CANH": {1}, "CANL": {2}}
    vertical = [["No.", "PCS Port Pin"], ["1", "485-B"], ["4", "CANH"], ["5", "CANL"], ["8", "485-B"]]
    assert witness.join_cells(vertical) == {"CANH": {4}, "CANL": {5}}


def test_the_same_table_turned_around_gives_the_same_pins():
    rows = [["Pin", "1", "2", "3", "4", "5", "6", "7", "8"], ["Definition", "CAN H", "CAN L", "GND", "", "", "", "", ""]]
    flipped = [[rows[0][0]] + rows[0][1:][::-1], [rows[1][0]] + rows[1][1:][::-1]]
    assert witness.join_cells(rows) == witness.join_cells(flipped) == {"CANH": {1}, "CANL": {2}}


def test_the_picture_question_names_no_wire_and_no_first_reading():
    q = witness.PICTURE_QUESTION.lower()
    assert "copy the cells exactly as printed" in q
    for word in ("wire", "can-h", "pin 4", "cable", "inverter", "battery"):
        assert word not in q


def port(doc, page, h, l):
    return {"doc": doc, "page": page, "name": "CAN", "pins": {h: "CAN-H", l: "CAN-L"}}


def mapped(a, b):
    ha, la = [n for n, v in a["pins"].items() if v == "CAN-H"][0], [n for n, v in a["pins"].items() if v == "CAN-L"][0]
    hb, lb = [n for n, v in b["pins"].items() if v == "CAN-H"][0], [n for n, v in b["pins"].items() if v == "CAN-L"][0]
    return {"wires_answer": "map", "a_port": a, "b_port": b, "calls": [0.01], "left_out": [], "settings": [],
            "wires": [{"signal": "CANH", "a_pin": ha, "b_pin": hb}, {"signal": "CANL", "a_pin": la, "b_pin": lb}]}


def test_a_map_stands_when_both_sides_have_a_witness_that_agrees(monkeypatch):
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [])
    monkeypatch.setattr(witness, "side_pins", lambda client, doc, page, port_name=None: ({"CANH": {7}, "CANL": {8}}, "text", [])
                        if doc == "inv" else ({"CANH": {1}, "CANL": {2}}, "picture", [0.002]))
    out = witness.check(None, mapped(port("inv", 1, 7, 8), port("bat", 23, 1, 2)))
    assert out["wires_answer"] == "map"
    assert out["witness"] == {"a": "text", "b": "picture"}
    assert out["calls"] == [0.01, 0.002]


def test_two_readings_that_differ_give_unsure_and_no_wire(monkeypatch):
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [])
    monkeypatch.setattr(witness, "side_pins", lambda client, doc, page, port_name=None: ({"CANH": {4}, "CANL": {5}}, "text", [])
                        if doc == "inv" else ({"CANH": {1}, "CANL": {2}}, "picture", [0.002]))
    out = witness.check(None, mapped(port("inv", 53, 4, 5), port("bat", 23, 2, 3)))  # the C5 answer
    assert out["wires_answer"] == "unsure" and out["wires"] is None
    assert out["unsure"]["side"] == "b" and out["unsure"]["doc"] == "bat" and out["unsure"]["page"] == 23
    assert out["unsure"]["text"] == "This paper prints its pins as a picture, and our two readings differ. Read it here:"


def test_no_witness_at_all_is_unsure_too(monkeypatch):
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [])
    monkeypatch.setattr(witness, "side_pins", lambda client, doc, page, port_name=None: ({"CANH": set(), "CANL": set()}, "none", []))
    out = witness.check(None, mapped(port("inv", 1, 7, 8), port("bat", 2, 1, 2)))
    assert out["wires_answer"] == "unsure"
    assert out["unsure"]["text"] == "We found no second reading of this paper's pins. Read it here:"


def test_a_text_witness_needs_no_call_and_a_picture_witness_asks_once_per_picture(monkeypatch):
    calls = []
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [])
    monkeypatch.setattr(witness, "pictures", lambda doc, page: [b"png1", b"png2"])
    client = FakeClient([json.dumps({"rows": [["Pin", "1", "2"], ["Definition", "CAN H", "CAN L"]]}),
                         json.dumps({"rows": [["nothing"]]})])
    found, how, cost = witness.side_pins(client, "bat", 23)
    assert {s: found[s] for s in ("CANH", "CANL")} == {"CANH": {1}, "CANL": {2}}
    assert how == "picture" and len(client.calls) == 2
    sent = client.calls[0][1][-1]["content"]
    assert any(p.get("type") == "image_url" for p in sent)


def test_a_large_cut_is_at_least_1600_pixels_wide():
    from engine import docs
    if not docs.doc_path("weco-5k3-xp").exists():
        pytest.skip("the maker's paper weco-5k3-xp is not in data/raw; fetch it with: python tools/fetch_papers.py")
    from PIL import Image
    import io
    cuts = witness.pictures("weco-5k3-xp", 23)
    assert cuts and all(Image.open(io.BytesIO(c)).width >= 1600 for c in cuts)


def test_a_pin_in_a_list_of_pins_wins_over_a_stray_number_nearby():
    # Luxpower SNA p15: pins 2 to 5 in a column, the labels in the next column, a stray "1" over the label column.
    words = [w(243, 390 + 11 * k, str(2 + k), line=k) for k in range(4)] + \
            [w(304, 413, "CANH", line=2), w(304, 424, "CANL", line=3), w(306, 378, "1", line=9)]
    assert witness.text_pins(words) == {"CANH": {4}, "CANL": {5}}


def test_a_pin_in_brackets_is_read():
    # Solis S6-EH2P LV p51: the labels in one row, "(Pin 5)" and "(Pin 4)" under them by column.
    words = [w(148, 144, "CAN-H", line=1), w(67, 144, "CAN-L", line=2), w(71, 174, "(Pin", line=3), w(90, 174, "5)", line=4),
             w(148, 174, "(Pin", line=5), w(167, 174, "4)", line=6)]
    assert witness.text_pins(words) == {"CANH": {4}, "CANL": {5}}


def test_pin_colon_label_wins_over_a_list_of_numbers_below():
    # UZ L051100-A p12: "Pin 1: CAN-H" / "Pin 5: CAN-L" / "Pin 2, 3, 4, 6, 7: NC", one item a line.
    words = [w(180, 308, "Pin", line=1), w(198, 308, "1:", line=1), w(207, 308, "CAN-H", line=1),
             w(180, 322, "Pin", line=2), w(198, 322, "5:", line=2), w(207, 322, "CAN-L", line=2),
             w(180, 336, "Pin", line=3), w(198, 336, "2,", line=3), w(209, 336, "3,", line=3), w(220, 336, "4,", line=3),
             w(231, 336, "6,", line=3), w(242, 336, "7:", line=3), w(253, 336, "NC", line=3)]
    assert witness.text_pins(words) == {"CANH": {1}, "CANL": {5}}


def test_code_finds_the_page_that_prints_the_pins(monkeypatch):
    # Luxpower LXP 3-6K: the reading named page 9 (meter tables); page 7 prints "4 BAT CAN H", "5 BAT CAN L".
    pages = {7: [w(40, 100 + 12 * k, str(k + 1), line=k) for k in range(8)] + [w(80, 136, "BAT CAN H", line=3),
                                                                             w(80, 148, "BAT CAN L", line=4)],
             9: [w(40, 100, "METER", line=1)]}
    monkeypatch.setattr(witness, "page_words", lambda doc, page: pages.get(page, []) if doc == "inv" else [])
    monkeypatch.setattr(witness, "side_pins", lambda client, doc, page, port_name=None: ({"CANH": {1}, "CANL": {2}}, "picture", [])
                        if doc == "bat" else (witness._empty(), "none", []))
    out = mapped(port("inv", 9, 4, 5), port("bat", 23, 1, 2))
    out["pages_sent"] = {"inv": [7, 8, 9], "bat": [23]}
    res = witness.check(None, out)
    assert res["wires_answer"] == "map"
    assert res["a_port"]["page"] == 7 and res["a_port"]["page_named"] == 9


def test_a_pin_table_wins_over_a_sentence(monkeypatch):
    table = [w(40, 100 + 12 * k, str(k + 1), line=k) for k in range(8)] + [w(80, 172, "CAN-H", line=6),
                                                                         w(80, 184, "CAN-L", line=7)]
    sentence = [w(40, 100, "VE.Can:", line=1), w(90, 100, "pin", line=1), w(110, 100, "7", line=1),
                w(120, 100, "CAN-H", line=1), w(160, 100, "pin", line=1), w(180, 100, "8", line=1),
                w(190, 100, "CAN-L", line=1)]
    monkeypatch.setattr(witness, "page_words", lambda doc, page: {88: sentence, 94: table}.get(page, []))
    monkeypatch.setattr(witness, "side_pins", lambda client, doc, page, port_name=None: (witness._empty(), "none", []))
    out = mapped(port("inv", 88, 7, 8), port("bat", 94, 7, 8))
    out["pages_sent"] = {"inv": [88, 94], "bat": [88, 94]}
    res = witness.check(None, out)
    assert res["a_port"]["page"] == 94


def test_a_picture_witness_must_agree_inside_one_picture(monkeypatch):
    # Deye SE-G10.2 p21: the IN port table (CANL 1, CANH 2) and the PCS port table (CANH 4, CANL 5) are two pictures.
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [])
    monkeypatch.setattr(witness, "pictures", lambda doc, page: [b"in", b"pcs"])
    replies = [json.dumps({"rows": [["No.", "PCS Port Pin"], ["1", "CANL"], ["2", "CANH"]]}),
               json.dumps({"rows": [["No.", "PCS Port Pin"], ["4", "CANH"], ["5", "CANL"]]})]
    verdict = witness.find_page(FakeClient(list(replies)), "bat", 21, [21], 2, 5, {})[0]
    assert verdict == "differ"  # CAN-H from one table, CAN-L from the other
    assert witness.find_page(FakeClient(list(replies)), "bat", 21, [21], 4, 5, {})[0] == "same"
