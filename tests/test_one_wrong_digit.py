"""Found in the fourth outside check: a model with one wrong digit ("SPF 500 ES", "US300C") got no suggestion and went on
to "not found". The suggestion of the last round needs the same digits, so that a sister model (US5000 for US3000C) is
never put in. Now a held brand with one letter or digit added or dropped gets that brand's held models that are one step
off, as presses. A changed digit stays a sister model (tests/test_names_check.py). The app never picks one by itself."""
from pathlib import Path

from engine import names_check


def pair(ib, im, bb, bm):
    return {"inverter": {"brand": ib, "model": im}, "battery": {"brand": bb, "model": bm}}


def models(out, side):
    return sorted(m["model"] for m in out["maybe"] if m["side"] == side)


def test_a_dropped_digit_in_the_inverter_offers_the_held_models():
    out = names_check.check(pair("Growatt", "SPF 500 ES", "Pylontech", "US3000C"))
    assert "SPF 5000 ES" in models(out, "inverter") and len(models(out, "inverter")) <= 4


def test_a_dropped_digit_in_the_battery_offers_the_held_model():
    out = names_check.check(pair("Growatt", "SPF 5000 ES", "Pylontech", "US300C"))
    assert models(out, "battery") == ["US3000C"]


def test_a_sister_model_two_steps_off_gets_nothing():
    assert names_check.check(pair("Growatt", "SPF 5000 ES", "Pylontech", "US5000")) is None


def test_a_changed_digit_is_a_sister_model_and_gets_nothing():
    assert names_check.check(pair("Deye", "SUN-8K-SG04LP1-EU", "Pylontech", "US3000C")) is None


def test_the_page_asks_and_never_picks():
    js = (Path(__file__).resolve().parent.parent / "app" / "app.js").read_text(encoding="utf-8")
    assert "one of these names?" in js
