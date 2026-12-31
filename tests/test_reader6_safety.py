"""The words "Read this table yourself" never shows a port our own rule refused
as a battery port, and never a page with no pin table. Secret set 5, J01: the screen showed the port between two
inverters (CAN-H 4, CAN-L 5) while the battery port is the other way round; J03 showed a page with no pin table."""
from engine import present

PAIR = {"inverter": {"brand": "Brand", "model": "KH10"}, "battery": {"brand": "Brand", "model": "LV5200"}}
B_PORT = {"doc": "some-battery", "page": 10, "name": "CAN", "pins": {"4": "CANL", "5": "CANH"}}


def wrong_port(side="a"):
    return {"wires_answer": "unsure", "wires": None, "a_port": None, "b_port": B_PORT,
            "manuals": {"a": "some-inverter", "b": "some-battery"},
            "unsure": {"side": side, "doc": "some-inverter", "page": 34, "port": "Parallel 1", "how": "wrong_port",
                       "text": "The CAN pins we found in this manual are for its Parallel 1 port, not for the battery."}}


def test_a_refused_port_is_never_shown_as_the_table_to_read():
    v = present.cable_view(wrong_port(), PAIR)
    assert v["kind"] == "no_port_table"
    assert "page" not in v and "picture" not in v and "page_picture" not in v
    assert v["heading"] == "We did not find the battery port's table in the inverter's manual"
    assert v["ask_maker"]["line"] == ("Hello. I want to join my KH10 to a Brand LV5200 battery with a data cable. Please send me the pin "
                                         "table of the BMS port of the KH10, so I can make that cable.")


def test_a_page_with_no_can_label_is_never_shown_as_the_table_to_read(monkeypatch):
    monkeypatch.setattr(present, "_can_labels", lambda doc, page: [])
    monkeypatch.setattr(present, "_has_page", lambda doc: True)
    cable = wrong_port()
    cable["unsure"].update({"how": "none", "page": 9, "port": "Blue color switch"})  # practice: a meter port's table
    v = present.cable_view(cable, PAIR)
    assert v["kind"] == "no_port_table" and "page" not in v


def test_a_table_printed_as_a_picture_is_still_the_table_to_read(monkeypatch):
    """Saved answers F10, F12, F13, G14: the page's text has no CAN word, but the pins are in a picture that a reading
    of the picture found (ocr, silent_proof) or the reader ran out (runaway). That page is the right one to read."""
    monkeypatch.setattr(present, "_can_labels", lambda doc, page: [])
    monkeypatch.setattr(present, "_has_page", lambda doc: True)
    monkeypatch.setattr(present, "pin_cut", lambda doc, page, labels, **k: f"/cuts/{doc}-{page}.png")
    for how in ("ocr", "silent_proof", "runaway"):
        cable = wrong_port()
        cable["unsure"].update({"how": how, "page": 25, "port": "CAN A"})
        assert present.cable_view(cable, PAIR)["kind"] == "unsure", how


def test_a_page_with_its_can_labels_is_still_the_table_to_read(monkeypatch):
    monkeypatch.setattr(present, "_can_labels", lambda doc, page: [("CAN-H", True), ("CAN-L", True)])
    monkeypatch.setattr(present, "_has_page", lambda doc: True)
    monkeypatch.setattr(present, "pin_cut", lambda doc, page, labels, **k: f"/cuts/{doc}-{page}.png")
    cable = wrong_port()
    cable["unsure"].update({"how": "text", "page": 30, "port": "BMS"})
    v = present.cable_view(cable, PAIR)
    assert v["kind"] == "unsure" and v["page"] == 30


def test_the_page_draws_the_no_port_table_screen():
    from pathlib import Path
    js = (Path(__file__).resolve().parents[1] / "app" / "app.js").read_text(encoding="utf-8")
    assert '"no_port_table"' in js
