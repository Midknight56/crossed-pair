"""Found in our own test walk: "Dey / SUN-6K-SG04LP1" got the offer "Dey SUN-6K-SG04LP1-EU" (still the wrong brand), and then
a second question for "Deye". A brand one letter off a held brand is asked about first, and every suggestion carries
the held brand's own name."""
from engine import names_check, present

PYL = {"brand": "Pylontech", "model": "US3000C"}


def test_a_brand_one_letter_off_is_asked_about_first():
    got = names_check.check({"inverter": {"brand": "Dey", "model": "SUN-6K-SG04LP1"}, "battery": PYL})
    assert got == {"swap": False, "maybe": [{"side": "inverter", "brand": "Deye", "model": "SUN-6K-SG04LP1"}]}


def test_the_right_brand_gets_no_brand_question():
    got = names_check.check({"inverter": {"brand": "Deye", "model": "SUN-6K-SG04LP1"}, "battery": PYL})
    assert not got or all(m["brand"] != "Deye" or m["model"] != "SUN-6K-SG04LP1" for m in got["maybe"])


def test_a_model_suggestion_carries_the_held_brand_name():
    got = present._maybe({"inverter": {"brand": "Dey", "model": "SUN-6K-SG04LP1"}, "battery": PYL})
    assert got and all(m["brand"] == "Deye" for m in got if m["side"] == "inverter")
    assert {"side": "inverter", "brand": "Deye", "model": "SUN-6K-SG04LP1-EU"} in got
