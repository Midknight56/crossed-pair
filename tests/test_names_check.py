"""Found in our own test walk: before the row question, a free code check looks at the typed names. Swapped boxes get
one "Swap them" offer; a typo gets one close name per side. The app never changes a name by itself."""
import tempfile
from pathlib import Path

from engine import names_check
from engine.serve import Server
from tools.first_test import lists_for
from engine import confirm

DEYE = {"brand": "Deye", "model": "SUN-6K-SG04LP1-EU"}
PYLON = {"brand": "Pylontech", "model": "US3000C"}


def _pair(inv, bat):
    return {"id": "web", "inverter": dict(inv), "battery": dict(bat)}


def test_swapped_boxes_are_seen_only_when_we_hold_both_manuals_the_other_way():
    assert names_check.check(_pair(PYLON, DEYE)) == {"swap": True, "maybe": []}
    assert names_check.check(_pair(DEYE, PYLON)) is None  # right way round: no question
    # a battery as the inverter, with a battery we do not hold: no swap offer
    assert names_check.check(_pair(PYLON, {"brand": "Acme", "model": "Box 9"})) is None


def test_a_typo_gets_one_close_name_per_side():
    out = names_check.check(_pair({"brand": "Deye", "model": "SUN-6K-SG04LP1-UE"}, {"brand": "Pylontec", "model": "US3000C"}))
    assert out == {"swap": False, "maybe": [
        {"side": "inverter", "brand": "Deye", "model": "SUN-6K-SG04LP1-EU"},
        {"side": "battery", "brand": "Pylontech", "model": "US3000C"}]}
    out = names_check.check(_pair({"brand": "Solis", "model": "S6-EH2P LV"}, {"brand": "Discover", "model": "HELOIS"}))
    assert out["maybe"] == [{"side": "battery", "brand": "Discover", "model": "HELIOS"}]  # the walk of 28 Dec


def test_another_model_is_never_offered():
    # other digits are another model; a sister model is not a typo
    assert names_check.check(_pair({"brand": "Deye", "model": "SUN-8K-SG04LP1-EU"}, PYLON)) is None
    assert names_check.check(_pair({"brand": "Felicity", "model": "IVEM6048-LV"}, PYLON)) is None
    assert names_check.check(_pair(DEYE, {"brand": "Pylontech", "model": "US5000"})) is None


def _server():
    return Server(Path(tempfile.mkdtemp()) / "spend.jsonl", saved_runs={}, live_fn=None, clock=lambda: 0,
                  public_first_day=None, public_last_day=None, per_visitor_per_hour=1000,
                  find_rows=lambda p: confirm.find_rows(p, lists_for(p)), confirm_fn=None)


def test_the_server_asks_about_the_names_before_the_row_question():
    s = _server()
    r = s.answer("1.2.3.4", _pair(PYLON, DEYE))
    assert r["state"] == "check_names" and r["swap"] is True and r["mode"] == "confirm"
    r = s.answer("1.2.3.4", _pair({"brand": "Deye", "model": "SUN-6K-SG04LP1-UE"}, PYLON))
    assert r["state"] == "check_names" and r["maybe"][0]["model"] == "SUN-6K-SG04LP1-EU"
    # "Keep what I typed": the row question as before, never a changed name
    r = s.answer("1.2.3.4", _pair({"brand": "Deye", "model": "SUN-6K-SG04LP1-UE"}, PYLON), confirm={"answer": "keep_names"})
    assert r["state"] in ("confirm_name", "not_found")
    assert s.answer("1.2.3.4", _pair(DEYE, PYLON))["state"] == "confirm_name"  # right names: straight to the rows


def test_the_page_shows_the_name_question():
    js = (Path(__file__).resolve().parents[1] / "app" / "app.js").read_text(encoding="utf-8")
    assert 'res.state === "check_names"' in js
    assert "It looks like the two boxes are swapped." in js and ">Swap them<" in js
    assert '"keep_names"' in js and "Keep what I typed" in js
