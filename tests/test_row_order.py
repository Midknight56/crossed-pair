"""Found in our own test walk: a row from a list of another maker's batteries is never offered, rows that name the typed battery
come first, and a list that rules the pair out is never dropped."""
from engine import proof, rows
from tools.first_test import lists_for
from tools.rows_table import pairs

DEYE_PYLON = {"inverter": {"brand": "Deye", "model": "SUN-6K-SG04LP1-EU"}, "battery": {"brand": "Pylontech", "model": "US3000C"}}
VICTRON_DEYE = {"inverter": {"brand": "Victron Energy", "model": "MultiPlus-II 48/5000"},
                "battery": {"brand": "Deye", "model": "SE-G5.1 Pro-B"}}


def _offered(pair):
    return rows.candidates(pair, lists_for(pair))["rows"]


def test_a_list_of_deye_batteries_is_not_offered_for_a_pylontech_battery():
    docs = [r["doc"] for r in _offered(DEYE_PYLON)]
    assert "deye-0002" not in docs
    first = _offered(DEYE_PYLON)[0]
    j = rows.judge(DEYE_PYLON, lists_for(DEYE_PYLON), first["ref"])
    assert j["kind"] == "yes" and j["setting"] == "Inverter Setup: 00"  # the first Yes gives the setting


def test_a_list_of_deye_batteries_stays_for_a_deye_battery():
    assert "deye-0002" in [r["doc"] for r in _offered(VICTRON_DEYE)]


def test_the_battery_maker_of_each_list():
    assert rows.battery_maker("deye-0002") == "Deye"  # Deye's own batteries, other inverters
    assert rows.battery_maker("deye-0133") is None  # Deye's inverters, batteries of other brands
    assert rows.battery_maker("pylontech-2.38") == "Pylontech"


def test_a_dropped_list_never_rules_a_known_pair_out():
    """SAFETY: every list left out for a pair can not name its battery, so its rows can never say no."""
    left_out = 0
    for p in pairs():
        for lid in lists_for(p):
            if rows.battery_can_be_on(p, lid):
                continue
            left_out += 1
            assert not [f for f in proof._prove_one(p, lid) if f["kind"] == "no"], (p.get("id"), lid)
    assert left_out > 0


def test_rows_that_name_the_battery_come_first():
    for p in pairs():
        offered = _offered(p)
        named = [rows.names_battery(p, lists_for(p), r) for r in offered]
        assert named == sorted(named, reverse=True), p.get("id")
