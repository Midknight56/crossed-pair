"""Cable reader version 4. Three repairs, from rows F02, F12, F13 and
F14 of the secret run of version 3, and one guard: the good refusal of F10 must stay."""
import json

from engine import ask, cable, docs, witness
from engine.client import FakeClient
from tools import cable_test, practice_ports


def w(x0, y0, text, line=0, width=None):
    width = width or 6 * len(text)
    return (x0, y0, x0 + width, y0 + 10, text, 0, line, 0)


def vertical(rows, x=40):
    out = []
    for k, (pin, label) in enumerate(rows):
        out += [w(x, 100 + 12 * k, str(pin), line=k), w(x + 40, 100 + 12 * k, label, line=k)]
    return out


PAIR = {"inverter": {"brand": "Victron Energy", "model": "Cerbo GX"}, "battery": {"brand": "BlueNova", "model": "BN"}}


def silent(a_port=None, b_port=None):
    return json.dumps({"a_ports": [a_port] if a_port else [], "b_ports": [b_port] if b_port else [],
                       "wires_answer": "papers_silent", "wires": None, "notes": "Victron VE.Can pinout is 7=CAN-H"})


def mapped():
    return json.dumps({"a_ports": [{"doc": "inv", "page": 88, "name": "VE.Can", "pins": {"7": "CAN-H", "8": "CAN-L"}}],
                       "b_ports": [{"doc": "bat", "page": 3, "name": "CAN", "pins": {"7": "CAN-H", "8": "CAN-L"}}],
                       "wires_answer": "map", "wires": [{"signal": "CAN-H", "a_pin": 7, "b_pin": 7},
                                                        {"signal": "CAN-L", "a_pin": 8, "b_pin": 8}], "notes": ""})


BPORT = {"doc": "bat", "page": 3, "name": "CAN", "pins": {"7": "CAN-H", "8": "CAN-L"}}


def setup(monkeypatch, label_pages):
    """Side a (inv) prints CAN-H and CAN-L on label_pages; side b (bat) prints them on page 3."""
    monkeypatch.setattr(ask, "_page_parts", lambda doc, pages: ([], {(doc, p): "CAN-H CAN-L" for p in pages}))
    monkeypatch.setattr(cable, "page_texts", lambda doc: {88: "VE.Can pin", 190: "CAN pin table"} if doc == "inv" else {3: "CAN"})
    pins = {("inv", p): vertical([(7, "CAN-H"), (8, "CAN-L")]) for p in label_pages}
    pins[("bat", 3)] = vertical([(7, "CAN-H"), (8, "CAN-L")])
    monkeypatch.setattr(witness, "page_words", lambda doc, page: pins.get((doc, page), []))
    monkeypatch.setattr(docs, "ocr_words", lambda doc, page: [])
    monkeypatch.setattr(witness.docs, "ocr_words", lambda doc, page: [])


# 1. "The papers do not say" needs a proof (F02, F13, F14).

def test_a_silent_side_whose_page_prints_both_labels_is_asked_once_more_with_the_page_named(monkeypatch):
    setup(monkeypatch, [88])
    client = FakeClient([silent(b_port=BPORT), mapped()])
    out = cable._read_one(client, PAIR, "inv", "bat", None)
    assert len(client.calls) == 2
    asked = json.dumps(client.calls[1][1])
    assert "page 88" in asked and "doc inv" in asked
    assert out["wires_answer"] == "map" and len(out["calls"]) == 2


def test_still_silent_after_the_second_ask_is_not_sure_with_both_pages(monkeypatch):
    setup(monkeypatch, [88])
    client = FakeClient([silent(b_port=BPORT), silent(b_port=BPORT)])
    out = cable._read_one(client, PAIR, "inv", "bat", None)
    assert out["wires_answer"] == "unsure" and out["wires"] is None
    u = out["unsure"]
    assert (u["side"], u["doc"], u["page"], u["how"]) == ("a", "inv", 88, "silent_proof")
    assert {(p["doc"], p["page"]) for p in u["pages"]} == {("inv", 88), ("bat", 3)}


def test_a_silent_side_with_no_printed_labels_stays_silent_with_one_call(monkeypatch):
    setup(monkeypatch, [])
    client = FakeClient([silent(b_port=BPORT)])
    out = cable._read_one(client, PAIR, "inv", "bat", None)
    assert len(client.calls) == 1 and out["wires_answer"] == "papers_silent"


def test_the_free_readers_labels_count_as_proof_too(monkeypatch):
    # F13: the Dyness table is a picture; the free reader reads CANH and CANL but not the pin numbers.
    setup(monkeypatch, [])
    monkeypatch.setattr(docs, "ocr_words", lambda doc, page: [w(200, 100, "CANH"), w(200, 112, "CANL", line=1)]
                        if (doc, page) == ("inv", 190) else [])
    client = FakeClient([silent(b_port=BPORT), silent(b_port=BPORT)])
    out = cable._read_one(client, PAIR, "inv", "bat", None)
    assert len(client.calls) == 2 and "page 190" in json.dumps(client.calls[1][1])
    assert out["wires_answer"] == "unsure" and out["unsure"]["page"] == 190


# 2. A plug may have 16 pins (F13, F14).

def test_the_question_does_not_limit_the_pin_table_to_an_rj45_plug():
    rules = ask.WIRING_RULES
    assert "16 pin" in rules
    assert "RJ45 pin table" not in rules and "EVERY RJ45" not in rules


# 3. The free reader misreads one digit (F12): a second reading of the cut table at another size; two of three agree.

GOODWE = vertical([(1, "485_A2"), (2, "NC"), (3, "485_B2"), (4, "CAN_H"), ("S", "CAN_L"), (6, "NC")])


def test_a_letter_in_a_column_of_pin_numbers_reads_as_its_digit():
    fixed = witness.pin_column_digits(GOODWE)
    assert witness.text_read(fixed)[0]["pairs"] == {(4, 5)}
    lone = [w(40, 100, "S"), w(80, 100, "CAN_H")]  # no column of numbers: an S stays an S
    assert witness.pin_column_digits(lone)[0][4] == "S"


def test_a_second_reading_that_agrees_with_ours_lets_the_wire_stand(monkeypatch):
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [])
    monkeypatch.setattr(docs, "ocr_words", lambda doc, page: vertical([(4, "CAN_H"), (3, "CAN_L")]))
    monkeypatch.setattr(docs, "ocr_again", lambda doc, page: GOODWE)
    verdict, page, how, _, costs = witness.find_page(None, "inv", 19, [19], 4, 5, {})
    assert (verdict, page, how, costs) == ("same", 19, "ocr_again", [])


def test_two_readings_that_differ_stay_not_sure(monkeypatch):
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [])
    monkeypatch.setattr(docs, "ocr_words", lambda doc, page: vertical([(4, "CAN_H"), (3, "CAN_L")]))
    for again in ([], vertical([(4, "CAN_H"), (6, "CAN_L")])):
        monkeypatch.setattr(docs, "ocr_again", lambda doc, page, a=again: a)
        assert witness.find_page(None, "inv", 19, [19], 4, 5, {})[0] == "differ"


def test_the_good_refusal_of_f10_stays(monkeypatch):
    # Deka DD5300 p25: the model read 2, 3; both readings of the free reader say 1, 2. Two of three say 1, 2: no wire.
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [])
    monkeypatch.setattr(docs, "ocr_words", lambda doc, page: vertical([(1, "CAN H"), (2, "CAN L"), (3, "GND")]))
    monkeypatch.setattr(docs, "ocr_again", lambda doc, page: vertical([(1, "CAN H"), (2, "CAN L"), (3, "GND")]))
    assert witness.find_page(None, "bat", 25, [25], 2, 3, {})[0] == "differ"


def test_the_text_layer_is_never_outvoted(monkeypatch):
    monkeypatch.setattr(witness, "page_words", lambda doc, page: vertical([(4, "CAN_H"), (3, "CAN_L")]))
    monkeypatch.setattr(docs, "ocr_words", lambda doc, page: [])
    monkeypatch.setattr(docs, "ocr_again", lambda doc, page: GOODWE)
    assert witness.find_page(None, "inv", 19, [19], 4, 5, {})[0] == "differ"


# Money: the test stop line is $4.00 in total; this job's practice at most $0.50.

def test_the_test_stop_line_is_four_dollars_in_every_harness():
    from engine.serve import TEST_BUDGET_DOLLARS
    assert cable_test.STOP_LINE == practice_ports.STOP_LINE == 4.00 <= TEST_BUDGET_DOLLARS


def test_the_practice_run_stops_at_its_cap():
    assert cable_test.PRACTICE_CAP == 0.80  # version 5 practice (tests/test_cable_5.py); version 4 had 0.50
    assert cable_test.over_cap(0.49, 0.50) and not cable_test.over_cap(0.10, 0.50)
