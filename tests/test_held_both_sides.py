"""Found in the fourth outside check (words against code): the text says that for any other model the app answers
"No manual for this one" and shows the models it holds. When BOTH boxes name models we hold no manual for, it showed
no models at all. Now it shows the held inverters and the held batteries."""
from pathlib import Path

from engine import present

ROOT = Path(__file__).resolve().parent.parent


def view(manuals):
    cable = {"wires_answer": "papers_silent", "reason": "We hold no manual for these.", "manuals": manuals}
    pair = {"inverter": {"brand": "Zorbatron", "model": "ZX-1"}, "battery": {"brand": "Quuxcell", "model": "Q-9"}}
    return present.cable_view(cable, pair)


def test_both_sides_missing_shows_both_held_lists():
    v = view({"a": None, "b": None})
    assert v["kind"] == "no_manual"
    sides = [h["side"] for h in v["held"]["sides"]]
    assert sides == ["inverter", "battery"]
    assert all(h["models"] for h in v["held"]["sides"])


def test_one_side_missing_is_as_before():
    v = view({"a": None, "b": "pylontech-us3000c-ul"})
    assert v["held"]["side"] == "inverter" and v["held"]["models"]


def test_the_page_draws_each_side():
    js = (ROOT / "app" / "app.js").read_text(encoding="utf-8")
    assert "h.sides" in js
