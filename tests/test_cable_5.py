"""Cable reader version 5.
The AI read the pins right in all 13 answers with pins; our own code around it lost the rows. Each test repairs a kind
of fault, not one table shape."""
import json

from engine import ask, cable, docs, schema, witness
from engine.client import FakeClient
from tools import cable_test


def w(x0, y0, text, line=0, width=None):
    width = width or 6 * len(text)
    return (x0, y0, x0 + width, y0 + 10, text, 0, line, 0)


def vertical(rows, x=40):
    out = []
    for k, (pin, label) in enumerate(rows):
        out += [w(x, 100 + 12 * k, str(pin), line=k), w(x + 40, 100 + 12 * k, label, line=k)]
    return out


PAIR = {"inverter": {"brand": "SolaX", "model": "X1"}, "battery": {"brand": "BlueNova", "model": "BN"}}
BPORT = {"doc": "bat", "page": 3, "name": "CAN", "pins": {"4": "CAN-H", "5": "CAN-L"}}


def port(page, name, h=4, l=5, doc="inv"):
    return {"doc": doc, "page": page, "name": name, "pins": {str(h): "CAN_H", str(l): "CAN_L"}}


def answer(a_ports, b_ports=(BPORT,), kind="map", h=(4, 4), l=(5, 5)):
    wires = [{"signal": "CAN-H", "a_pin": h[0], "b_pin": h[1]}, {"signal": "CAN-L", "a_pin": l[0], "b_pin": l[1]}]
    return json.dumps({"a_ports": list(a_ports), "b_ports": list(b_ports), "wires_answer": kind,
                       "wires": wires if kind == "map" else None, "notes": ""})


def texts(pages):
    return {(d, p): "CAN_H CAN_L" for d, ps in pages.items() for p in ps}


def setup(monkeypatch, inv_pages, words=None, ranked=(69, 73, 36, 98)):
    """inv_pages: {page: text}. words: {(doc, page): words} for the witness; default a clean 4, 5 table on every page."""
    monkeypatch.setattr(ask, "_page_parts", lambda doc, pages: ([{"type": "text", "text": f"page {p}"} for p in pages],
                                                                {(doc, p): "CAN_H CAN_L" for p in pages}))
    monkeypatch.setattr(cable, "page_texts", lambda doc: inv_pages if doc == "inv" else {3: "CAN-H CAN-L pin"})
    monkeypatch.setattr(cable, "rank_pages", lambda t, top=4: ([(p, 1) for p in ranked if p in t] +
                                                              [(p, 1) for p in sorted(t) if p not in ranked])[:top])
    table = vertical([(4, "CAN_H"), (5, "CAN_L")])
    words = words or {}
    monkeypatch.setattr(witness, "page_words", lambda doc, page: words.get((doc, page), table))
    monkeypatch.setattr(witness.docs, "ocr_words", lambda doc, page: [])
    monkeypatch.setattr(docs, "ocr_words", lambda doc, page: [])
    monkeypatch.setattr(witness.docs, "ocr_again", lambda doc, page: [])


SOLAX = {69: "PARALLEL_1 PIN 4 CAN_H 5 CAN_L PARALLEL_2 4 CAN_H 5 CAN_L", 70: "BMS 4 BMS_CANH 5 BMS_CANL",
         73: "Meter CT pin", 36: "COM", 98: "other"}


# 1. Never pins from a port that is not for the battery (G07, G13).

def test_a_parallel_port_alone_is_never_the_inverters_battery_port():
    raw = json.loads(answer([port(69, "PARALLEL_1")]))
    out = schema.validate_wiring(raw, texts({"inv": [69], "bat": [3]}))
    assert out["wires_answer"] != "map" and out["a_port"] is None
    assert out["wrong_port"] == {"side": "a", "doc": "inv", "page": 69, "name": "PARALLEL_1"}


def test_each_kind_of_other_port_is_refused_and_the_bms_port_is_kept():
    for name in ("PARALLEL_2", "Meter/CT", "CT", "DRM", "EMS", "Ethernet", "COM debug", "SYNC"):
        raw = json.loads(answer([port(69, name)]))
        assert schema.validate_wiring(raw, texts({"inv": [69], "bat": [3]}))["a_port"] is None, name
    for name in ("BMS", "BAT", "CAN/RS485-2 Port", "BMS communication cable", "Battery CAN"):
        raw = json.loads(answer([port(69, name)]))
        assert schema.validate_wiring(raw, texts({"inv": [69], "bat": [3]}))["wires_answer"] == "map", name


def test_a_battery_port_named_ems_or_link_stays_a_battery_port():
    """The rule is for the inverter only. G11's battery port is the EMS port; G07's is Link IN."""
    for name in ("EMS communication port (host computer communication)", "Link IN"):
        raw = json.loads(answer([port(54, "BMS")], [dict(BPORT, name=name)]))
        assert schema.validate_wiring(raw, texts({"inv": [54], "bat": [3]}))["wires_answer"] == "map", name


def test_with_a_bms_port_beside_it_the_parallel_port_is_dropped():
    raw = json.loads(answer([port(69, "PARALLEL_1"), port(70, "BMS")]))
    out = schema.validate_wiring(raw, texts({"inv": [69, 70], "bat": [3]}))
    assert out["wires_answer"] == "map" and out["a_port"]["name"] == "BMS"


def test_only_a_wrong_port_asks_again_with_more_pages_and_takes_the_battery_port(monkeypatch):
    setup(monkeypatch, {69: SOLAX[69], 73: "Meter CT pin", 36: "COM", 98: "other", 71: "x", 40: "y"})
    client = FakeClient([answer([port(69, "PARALLEL_1")]), answer([port(71, "BMS")])])
    out = cable._read_one(client, PAIR, "inv", "bat", None)
    assert len(client.calls) == 2
    asked = json.dumps(client.calls[1][1])
    assert "PARALLEL_1" in asked and "page 71" in asked  # a page not sent before, and the port named
    assert out["wires_answer"] == "map" and out["a_port"]["name"] == "BMS"


def test_still_only_a_wrong_port_is_not_sure(monkeypatch):
    setup(monkeypatch, {69: SOLAX[69], 73: "Meter CT pin", 36: "COM", 98: "other"})
    client = FakeClient([answer([port(69, "PARALLEL_1")]), answer([port(69, "PARALLEL_1")])])
    out = cable._read_one(client, PAIR, "inv", "bat", None)
    assert out["wires_answer"] == "unsure" and out["wires"] is None
    assert (out["unsure"]["how"], out["unsure"]["page"]) == ("wrong_port", 69)
    assert "PARALLEL_1" in out["unsure"]["text"]


# 2. A table that goes on to the next page (G07, G13).

def test_the_next_page_goes_along_when_it_goes_on_with_a_sent_port_table(monkeypatch):
    setup(monkeypatch, SOLAX)
    client = FakeClient([answer([port(70, "BMS")])])
    out = cable._read_one(client, PAIR, "inv", "bat", None)
    assert out["pages_sent"]["inv"][:2] == [69, 70]


def test_a_next_page_without_can_labels_is_not_added(monkeypatch):
    setup(monkeypatch, {69: SOLAX[69], 70: "Grid connection steps", 73: "x", 36: "y", 98: "z"})
    client = FakeClient([answer([port(69, "BMS")])])
    out = cable._read_one(client, PAIR, "inv", "bat", None)
    assert 70 not in out["pages_sent"]["inv"]


# 3. The second reader works by place, and reads pins written in words (G01 to G04, G12).

def test_a_clear_text_layer_is_never_outvoted_by_the_free_reader(monkeypatch):
    """Fox H1 page 24: the text layer gives 5, 4; the free reader drops the row of pin numbers and gives 8, 4."""
    text = [w(40 + 50 * k, 100, str(k + 1)) for k in range(8)] + [w(40 + 50 * 3, 115, "BMS-CANL"),
                                                                   w(40 + 50 * 4, 115, "BMS-CANH")]
    ocr = [w(40 + 50 * 4, 60, "8"), w(40 + 50 * 3, 115, "BMS-CANL", line=1), w(40 + 50 * 4, 115, "BMS-CANH", line=1)]
    monkeypatch.setattr(witness, "page_words", lambda doc, page: text)
    monkeypatch.setattr(witness.docs, "ocr_words", lambda doc, page: ocr)
    monkeypatch.setattr(witness.docs, "ocr_again", lambda doc, page: ocr)
    verdict, page, how, _, _ = witness.find_page(None, "fox", 24, [24], 5, 4, {})
    assert (verdict, how) == ("same", "text")


def test_pins_written_in_words_are_read(monkeypatch):
    lines = [["CAN", "port", "CANH---pin1", "CANL-", "--pin2"], ["BAT", "CAN", "Port", "CANH---pin4", "CANL---pin5"]]
    words = [w(40 + 70 * k, 100 + 20 * i, t, line=i) for i, line in enumerate(lines) for k, t in enumerate(line)]
    found, _ = witness.text_read(words)
    assert found["pairs"] == {(1, 2), (4, 5)}  # two ports on one page, never the mix 1, 5
    for text, pair in (("Pin 4: CAN-H Pin 5: CAN-L", (4, 5)), ("4 = CAN_H 5 = CAN_L", (4, 5)),
                       ("CAN\u2010H\u2014pin 7 CAN\u2010L\u2014pin 8", (7, 8)), ("pin7=CANH, pin8=CANL", (7, 8))):
        ws = [w(40 + 60 * k, 100, t) for k, t in enumerate(text.split())]
        assert witness.text_read(ws)[0]["pairs"] == {pair}, text


def test_a_number_label_like_canh1_is_can_h():
    assert schema.norm_signal("CANH1") == "CANH" and schema.norm_signal("CANL1") == "CANL"
    assert schema.norm_signal("CAN1H") == "CANH"


# 4. "The papers do not say" may not go against its own pins (G10).

def test_silent_with_can_pins_for_both_ports_goes_on_as_a_cable():
    b = {"doc": "bat", "page": 9, "name": "RS485 & CAN", "pins": {"1": "NC", "4": "CANH1", "5": "CANL1"}}
    a = {"doc": "inv", "page": 24, "name": "BMS", "pins": {"4": "BMS-CANL", "5": "BMS-CANH"}}
    raw = json.loads(answer([a], [b], kind="papers_silent"))
    out = schema.validate_wiring(raw, texts({"inv": [24], "bat": [9]}))
    assert out["wires_answer"] == "map"
    assert [(x["signal"], x["a_pin"], x["b_pin"]) for x in out["wires"]] == [("CANH", 5, 4), ("CANL", 4, 5)]
    assert any("said the papers do not say" in d for d in out["downgraded"])


def test_silent_with_one_side_missing_stays_silent():
    raw = json.loads(answer([], kind="papers_silent"))
    assert schema.validate_wiring(raw, texts({"bat": [3]}))["wires_answer"] == "papers_silent"


# 5. A reply that runs on (G14).

def test_a_reply_that_runs_on_twice_is_asked_again_with_only_the_pin_page_of_each_side(monkeypatch):
    setup(monkeypatch, {24: "BMS PIN 1 2 3 4 5 CANL CANH", 25: "x", 36: "y", 21: "z"}, ranked=(25, 24, 36, 21))
    monkeypatch.setattr(ask.docs, "search_texts", lambda doc: {24: "BMS PIN 1 2 3 4 5 CANL CANH", 25: "x", 36: "y",
                                                               21: "z"} if doc == "inv" else {3: "CAN-H CAN-L pin"})
    cut = {"text": "{\"a_ports\": [", "cut": True}
    client = FakeClient([cut, cut, answer([port(24, "BMS")])])
    out = ask.read_wiring(client, PAIR, "inv", [25, 24, 36, 21], "bat", [3])
    assert len(client.calls) == 3
    assert "page 24" in json.dumps(client.calls[2][1]) and "page 25" not in json.dumps(client.calls[2][1])
    assert out["wires_answer"] == "map" and out["pages_sent"] == {"inv": [24], "bat": [3]}


def test_runs_on_a_third_time_is_not_sure(monkeypatch):
    monkeypatch.setattr(ask, "_page_parts", lambda doc, pages: ([], {(doc, p): "" for p in pages}))
    monkeypatch.setattr(ask.docs, "search_texts", lambda doc: {})
    cut = {"text": "{", "cut": True}
    out = ask.read_wiring(FakeClient([cut, cut, cut]), PAIR, "inv", [25, 24], "bat", [3])
    assert out["wires_answer"] == "unsure" and out["unsure"]["how"] == "runaway"


# 6. A second AI reading as witness, only when our code finds nothing or differs.

def question(client):
    return json.dumps(client.calls[-1][1])


def test_the_second_ai_reading_agrees_and_counts_when_our_readers_find_nothing(monkeypatch):
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [w(40, 40, "word")] * 30)  # a text layer, no pins
    monkeypatch.setattr(witness.docs, "ocr_words", lambda doc, page: [])
    monkeypatch.setattr(witness, "page_cut_png", lambda doc, page: b"png")
    client = FakeClient([json.dumps({"can_h": 1, "can_l": 2})])
    verdict, page, how, _, _ = witness.find_page(client, "sofar", 16, [16], 1, 2, {}, port_name="CAN port")
    assert (verdict, how) == ("same", "second_ai") and len(client.calls) == 1
    q = question(client)
    assert "CAN port" in q and "CAN-H" in q and "\"1\"" not in q  # the first answer is not in it


def test_the_second_ai_reading_that_differs_gives_no_wire(monkeypatch):
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [w(40, 40, "word")] * 30)
    monkeypatch.setattr(witness.docs, "ocr_words", lambda doc, page: [])
    monkeypatch.setattr(witness, "page_cut_png", lambda doc, page: b"png")
    client = FakeClient([json.dumps({"can_h": 2, "can_l": 3})])
    verdict, *_ = witness.find_page(client, "sofar", 16, [16], 1, 2, {}, port_name="CAN port")
    assert verdict == "differ"


def test_the_second_ai_reading_never_goes_against_a_clear_text_layer(monkeypatch):
    table = vertical([(2, "CAN-H"), (3, "CAN-L"), (1, "GND")])
    monkeypatch.setattr(witness, "page_words", lambda doc, page: table)
    monkeypatch.setattr(witness.docs, "ocr_words", lambda doc, page: [])
    client = FakeClient([json.dumps({"can_h": 1, "can_l": 2})])
    verdict, _, how, _, _ = witness.find_page(client, "deka", 25, [25], 1, 2, {}, port_name="CAN")
    assert (verdict, how) == ("differ", "text") and not client.calls


def test_the_second_ai_reading_on_a_picture_page_follows_the_deka_finding(monkeypatch):
    """Deka page 25 decides it. SECOND_AI_PICTURES says what the live test found."""
    monkeypatch.setattr(witness, "page_words", lambda doc, page: [])  # a picture page: no text layer
    monkeypatch.setattr(witness.docs, "ocr_words", lambda doc, page: [])
    monkeypatch.setattr(witness, "page_cut_png", lambda doc, page: b"png")
    monkeypatch.setattr(witness, "pictures", lambda doc, page: [])
    client = FakeClient([json.dumps({"can_h": 1, "can_l": 2})])
    verdict, _, how, _, _ = witness.find_page(client, "pic", 25, [25], 1, 2, {}, port_name="CAN")
    if witness.SECOND_AI_PICTURES:
        assert (verdict, how) == ("same", "second_ai")
    else:
        assert verdict != "same" and not client.calls


# The practice of version 5.

def test_the_practice_cap_of_version_5():
    assert cable_test.PRACTICE_CAP == 0.80 and cable_test.PRACTICE_START == "2026-12-28T21:20:00"


def test_two_ports_written_in_words_take_the_pair_of_the_named_port_only():
    """Sofar HYD-ES page 16 (free check, 28 Dec 2026): the inverter's CAN port is pins 1, 2; the battery end of the
    same cable is pins 4, 5 on the next line. Pins 4, 5 may never confirm the inverter's CAN port."""
    lines = [["CAN", "port", "CANH---pin1", "CANL---pin2"], ["BAT", "CAN", "Port", "CANH---pin4", "CANL---pin5"]]
    words = [w(40 + 70 * k, 100 + 20 * i, t, line=i) for i, line in enumerate(lines) for k, t in enumerate(line)]
    assert witness.text_read(words, port_name="CAN port")[0]["pairs"] == {(1, 2)}
    assert witness.text_read(words, port_name="BAT CAN Port")[0]["pairs"] == {(4, 5)}
    assert witness.text_read(words, port_name="BMS")[0]["pairs"] == set()  # no line names it: the second AI decides
    one = [w(40 + 70 * k, 100, t) for k, t in enumerate(["CANH---pin1", "CANL---pin2"])]
    assert witness.text_read(one, port_name="BMS")[0]["pairs"] == {(1, 2)}  # one pair alone needs no name


def test_one_port_name_with_two_pairs_gives_no_pair_and_the_second_ai_is_told_the_side(monkeypatch):
    """Sofar HYD-ES p16 prints "CAN port" twice: the inverter's (1, 2) and, under the battery's heading, (4, 5)."""
    lines = [["CAN", "port", "CANH---pin1", "CANL---pin2"], ["CAN", "Port", "CANH---pin4", "CANL---pin5"]]
    words = [w(40 + 70 * k, 100 + 20 * i, t, line=i) for i, line in enumerate(lines) for k, t in enumerate(line)]
    assert witness.text_read(words, port_name="CAN port")[0]["pairs"] == set()
    monkeypatch.setattr(witness, "page_words", lambda doc, page: words + [w(40, 300, "word")] * 30)
    monkeypatch.setattr(witness.docs, "ocr_words", lambda doc, page: [])
    monkeypatch.setattr(witness, "page_cut_png", lambda doc, page: b"png")
    client = FakeClient([json.dumps({"can_h": 1, "can_l": 2})])
    verdict, _, how, _, _ = witness.find_page(client, "sofar", 16, [16], 1, 2, {}, port_name="CAN port", side="a")
    assert (verdict, how) == ("same", "second_ai") and "of the inverter" in question(client)


def test_one_ask_never_sends_more_than_eight_pictures(monkeypatch):
    """Live practice, 28 Dec 2026, 9:36 PM: Token Factory HTTP 400 "At most 8 image(s) may be provided in one prompt"
    once a next page went along. The lowest-ranked pages of the side with more pages are left out first."""
    monkeypatch.setattr(ask, "_page_parts", lambda doc, pages: (
        [{"type": "image_url", "image_url": {"url": f"{doc}{p}"}} for p in pages], {(doc, p): "" for p in pages}))
    client = FakeClient([answer([port(69, "BMS")])])
    out = ask.read_wiring(client, PAIR, "inv", [69, 70, 73, 36, 98, 40], "bat", [3, 4, 5, 6])
    images = [c for c in client.calls[0][1][1]["content"] if c["type"] == "image_url"]
    assert len(images) == 8
    assert out["pages_sent"] == {"inv": [69, 70, 73, 36], "bat": [3, 4, 5, 6]}
