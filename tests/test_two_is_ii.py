"""Found in our own test walk: "Multiplus 2 48/5000" ended in "No manual", though MultiPlus-II 48/5000 is held. In a model
name 2 and II are the same: the held name is offered with one press, and the app never picks it by itself."""
from engine import names_check
from engine.cable import manuals_for

BAT = {"brand": "Deye", "model": "SE-G5.1 Pro-B"}


def test_multiplus_2_is_offered_as_multiplus_ii():
    pair = {"inverter": {"brand": "Victron", "model": "Multiplus 2 48/5000"}, "battery": BAT}
    got = names_check.check(pair)
    assert got and {"side": "inverter", "brand": "Victron Energy", "model": "MultiPlus-II 48/5000"} in got["maybe"]


def test_the_app_never_swaps_it_by_itself():
    pair = {"inverter": {"brand": "Victron", "model": "Multiplus 2 48/5000"}, "battery": BAT}
    assert not manuals_for(pair)["a"]  # the typed name is kept until the person presses the offer


def test_other_digits_are_another_model():
    pair = {"inverter": {"brand": "Victron", "model": "Multiplus 2 48/3500"}, "battery": BAT}
    got = names_check.check(pair) or {"maybe": []}
    assert not any(m["side"] == "inverter" for m in got["maybe"])
