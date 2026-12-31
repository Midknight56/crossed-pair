"""The false match of the sealed rows, and its kin.

"SUN-3/3.6/5/6K-SG04LP1-EU" gave the loose piece "SUN-3"; the model "SUN-3K-SG03LP1-EU" was cut down to
"SUN-3K" and they "matched". SG03 and SG04 are two different models. A piece of a slash name always carries the
head and the tail of the whole name. A model whose last codes were cut off never matches with a second loosening.
"""
from engine import proof

DEYE = "SUN-3/3.6/5/6K-SG04LP1-EU"


def inv(model, brand="Deye"):
    return {"brand": brand, "model": model}


def test_a_slash_name_gives_only_whole_names():
    e = proof.entries(DEYE)
    for k in ("3", "3.6", "5", "6"):
        assert f"SUN-{k}K-SG04LP1-EU" in e
    assert not [x for x in e if x in ("SUN-3", "SUN-3.6", "SUN-5", "SUN-3K", "6K-SG04LP1-EU")]


def test_sg03_is_not_sg04():
    assert proof.names_model(DEYE, inv("SUN-3K-SG03LP1-EU")) == 0
    assert proof.names_model(DEYE, inv("SUN-3.6K-SG03LP1-EU")) == 0


def test_the_printed_model_still_matches():
    assert proof.names_model(DEYE, inv("SUN-5K-SG04LP1-EU")) == 3
    assert proof.names_model(DEYE, inv("SUN-3.6K-SG04LP1-EU")) == 3


def test_other_slash_shapes_keep_their_whole_names():
    assert {"SI4.4M-12", "SI6.0H-12", "SI8.0H-12"} <= set(proof.entries("SI4.4M /6.0H/8.0H-12"))
    assert {"GS-MPPT-60M-200V", "GS-MPPT-80M-200V", "GS-MPPT-100M-200V"} <= set(proof.entries("GS-MPPT-60M/80M/100M-200V"))
    assert {"TSOL-H-3.0~6.0K-H", "TSOL-A-3.0~6.0K-H"} <= set(proof.entries("TSOL-H/A-3.0~6.0K-H"))
    assert {"XTH6000-48", "XTH8000-48"} <= set(proof.entries("XTH6000-48/ XTH8000-48"))
    assert {"EH", "BH"} <= set(proof.entries("EH/BH"))
    for loose in ("GS-MPPT-60M", "TSOL-H", "SI4.4M", "SI6.0H"):
        assert loose not in proof.entries({"GS-MPPT-60M": "GS-MPPT-60M/80M/100M-200V", "TSOL-H": "TSOL-H/A-3.0~6.0K-H",
                                           "SI4.4M": "SI4.4M /6.0H/8.0H-12", "SI6.0H": "SI4.4M /6.0H/8.0H-12"}[loose])


def test_a_cut_model_never_takes_a_second_loosening():
    # cut to "SUN-5K", then "SUN-5 series" would be a series row on top: two loosenings
    assert proof._match_one("SUN-5 series", "SUN-5K", "Deye", cut=True) == 0
    assert proof._match_one("SUN-5K-EU", "SUN-5K", "Deye", cut=True) == 0  # cut and a region code
    # cut to "SUN-5K", then trailing numbers of the model on top
    assert proof.model_matches("SUN", inv("SUN-5K-SG03LP1-EU")) == 0


def test_a_list_that_leaves_off_the_last_code_still_matches():
    assert proof.model_matches("SUN-12K-SG01HP3-EU", inv("SUN-12K-SG01HP3-EU-AM2")) == 2
