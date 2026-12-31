"""Found in the fourth outside check.
1. After "No" to the Pylontech row and then "Show the cable from the two manuals", the page said "No list we have names
   this pair. No maker says that these two will talk." The list had just named the pair; the person said the row is
   not theirs. The page now says what happened, and only in that case.
2. A held inverter with a made up battery got "We did not find your inverter on this list." No list was searched at all:
   we hold none from Growatt or from the battery's maker. The words now name the box that was not found."""
from tools import dev_server

REFUSED = "You said that this row is not yours, so no list row stands behind this cable."


def pair(ib, im, bb, bm):
    return {"id": "web", "inverter": {"brand": ib, "model": im}, "battery": {"brand": bb, "model": bm}}


def test_no_then_cable_says_the_person_said_no():
    s = dev_server.make_server()
    p = pair("Growatt", "SPF 5000 ES", "Pylontech", "US3000C")
    row = next(x for x in s.answer("t", p)["rows"] if x.get("can_confirm"))
    out = s.answer("t", p, confirm={"ref": row["ref"], "answer": "no"})
    assert out["state"] == "not_found"
    a = s.answer("t", p, confirm={"answer": "cable", "refused": [row["ref"]]})["answer"]
    assert a["text"] == REFUSED and "No maker says" not in (a.get("caveat") or "")


def test_cable_with_no_list_row_keeps_the_no_list_words():
    s = dev_server.make_server()
    p = pair("Growatt", "SPF 5000 ES", "Zorbatron", "ZX-9000")
    a = s.answer("t", p, confirm={"answer": "cable", "refused": []})["answer"]
    assert a["text"] == "No list we have names this pair."


def test_no_list_at_all_names_both_makers():
    out = dev_server.make_server().answer("t", pair("Growatt", "SPF 5000 ES", "Zorbatron", "ZX-9000"))
    assert out["state"] == "not_found"
    assert out["text"] == "We hold no maker's list for Growatt or for Zorbatron." and out["side"] == "pair"


def test_the_battery_makers_list_misses_the_inverter():
    out = dev_server.make_server().answer("t", pair("Zorbatron", "ZX-9000", "Pylontech", "US3000C"))
    assert out["text"] == "We did not find your inverter on this list." and out["side"] == "inverter"


def test_the_page_labels_the_box_that_was_not_found():
    from pathlib import Path
    js = (Path(__file__).resolve().parent.parent / "app" / "app.js").read_text(encoding="utf-8")
    assert "Your battery" in js and "Your pair" in js
