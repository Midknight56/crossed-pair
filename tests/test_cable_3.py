"""Cable reader version 3: the free reader's words (OCR) as a witness and for
the page search, one table for the pair, one more try after a runaway reply."""
import json

from engine import ask, docs, witness
from engine.client import FakeClient


def w(x0, y0, text, line=0, width=None):
    width = width or 6 * len(text)
    return (x0, y0, x0 + width, y0 + 10, text, 0, line, 0)


def vertical(rows):
    """A pin list: pin number left, label right, one row each, 12 pt apart."""
    out = []
    for k, (pin, label) in enumerate(rows):
        out += [w(40, 100 + 12 * k, str(pin), line=k), w(80, 100 + 12 * k, label, line=k)]
    return out


def test_the_free_readers_words_come_as_page_words(tmp_path, monkeypatch):
    monkeypatch.setattr(docs, "WORDS", tmp_path)
    monkeypatch.setattr(docs, "words_path", lambda doc: tmp_path / "x.json")
    (tmp_path / "x.json").write_text(json.dumps({"doc": "bat", "pages": {"23": [["CAN", 10, 20, 30, 28, 4], ["H", 32, 20, 38, 28, 4]]}}))
    got = docs.ocr_words("bat", 23)
    assert got == [(10, 20, 30, 28, "CAN", 4, 4, 0), (32, 20, 38, 28, "H", 4, 4, 1)]
    assert docs.ocr_words("bat", 24) == []


def test_the_page_search_gets_the_free_readers_words_once(monkeypatch):
    monkeypatch.setattr(docs, "page_texts", lambda doc: {1: "Pin table CAN", 2: "Safety"})
    monkeypatch.setattr(docs, "ocr_texts", lambda doc: {1: "Pin table CAN CANH CANL", 2: "Safety", 3: "RJ45 CANH"})
    got = docs.search_texts("bat")
    assert got[1].split().count("CAN") == 1 and "CANH" in got[1] and got[3] == "RJ45 CANH"


def test_a_pin_list_with_two_ports_never_confirms_the_mix():
    found = witness.text_read(vertical([(1, "CAN-H"), (2, "CAN-L"), (3, "GND"), (4, "CAN-H"), (5, "CAN-L")]))[0]
    assert found["pairs"] == {(1, 2), (4, 5)}
    assert witness.agree(found, 1, 2) == "same" and witness.agree(found, 4, 5) == "same"
    assert witness.agree(found, 1, 5) == "differ"


def test_the_free_reader_confirms_a_picture_table_with_no_call(monkeypatch):
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [])
    monkeypatch.setattr(docs, "ocr_words", lambda doc, page: vertical([(1, "CAN H"), (2, "CAN L")]) if page == 23 else [])
    verdict, page, how, found, costs = witness.find_page(None, "bat", 23, [23], 1, 2, {})
    assert (verdict, page, how, costs) == ("same", 23, "ocr", [])


def test_the_free_reader_finds_the_page_when_the_named_page_is_wrong(monkeypatch):
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [])
    monkeypatch.setattr(docs, "ocr_words", lambda doc, page: vertical([(4, "BAT CAN H"), (5, "BAT CAN L")]) if page == 7 else [])
    verdict, page, how, _, _ = witness.find_page(None, "inv", 9, [7, 9], 4, 5, {})
    assert (verdict, page, how) == ("same", 7, "ocr")


def test_a_witness_on_the_named_page_that_finds_other_pins_makes_it_unsure(monkeypatch):
    # The named page's own words say 1 and 2; another page has 2 and 3. The reading 2, 3 must not stand.
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [])
    monkeypatch.setattr(docs, "ocr_words", lambda doc, page: {23: vertical([(1, "CAN H"), (2, "CAN L")]),
                                                             30: vertical([(2, "CAN H"), (3, "CAN L")])}.get(page, []))
    assert witness.find_page(None, "bat", 23, [23, 30], 2, 3, {})[0] == "differ"


def test_the_picture_look_runs_only_when_both_word_witnesses_lack_a_label(monkeypatch):
    calls = []
    monkeypatch.setattr(witness, "page_words", lambda doc, page: vertical([(1, "CAN H")]))
    monkeypatch.setattr(docs, "ocr_words", lambda doc, page: [])
    monkeypatch.setattr(witness, "side_pins", lambda client, doc, page, port_name=None: calls.append(page) or (witness._empty(), "none", []))
    witness.find_page(None, "bat", 23, [23], 1, 2, {})
    assert calls == [23]
    calls.clear()
    monkeypatch.setattr(docs, "ocr_words", lambda doc, page: vertical([(1, "CAN H"), (2, "CAN L")]))
    witness.find_page(None, "bat", 23, [23], 1, 2, {})
    assert calls == []


GOOD = json.dumps({"a_ports": [], "b_ports": [], "wires_answer": "papers_silent", "wires": None, "notes": "none printed"})


def test_a_runaway_reply_gets_one_more_try_with_8000_tokens(monkeypatch):
    monkeypatch.setattr(ask, "_page_parts", lambda doc, pages: ([], {}))
    client = FakeClient([{"text": "", "cut": True}, GOOD])
    pair = {"inverter": {"brand": "A", "model": "B"}, "battery": {"brand": "C", "model": "D"}}
    out = ask.read_wiring(client, pair, "inv", [1], "bat", [2])
    assert len(client.calls) == 2 and client.kws[1]["max_tokens"] == 8000 and client.kws[1]["temperature"] == 0.2
    assert out["wires_answer"] == "papers_silent" and len(out["calls"]) == 2


def test_two_runaway_replies_are_unsure(monkeypatch):
    monkeypatch.setattr(ask, "_page_parts", lambda doc, pages: ([], {}))
    client = FakeClient([{"text": "", "cut": True}, {"text": "{", "cut": True}])
    pair = {"inverter": {"brand": "A", "model": "B"}, "battery": {"brand": "C", "model": "D"}}
    out = ask.read_wiring(client, pair, "inv", [1], "bat", [2])
    assert len(client.calls) == 2 and out["wires_answer"] == "unsure" and out["wires"] is None


def test_numbers_on_a_switch_picture_are_not_pins():
    # Luxpower LXP 3-6K p7: the switch pictures over the tables print "1 2" twice; the blue table's pins are on the left.
    words = [w(274, 464 + 14 * k, str(k + 1), line=k) for k in range(8)] + \
            [w(227, 439, "1", line=20), w(233, 439, "2", line=20), w(357, 439, "1", line=20), w(363, 439, "2", line=20),
             w(336, 506, "CAN H", line=3), w(336, 520, "CAN L", line=4)]
    found = witness.text_read(words)[0]
    assert found["pairs"] == {(4, 5)}
