from engine.score import score_verdict, score_wiring, tally


def test_match_yes():
    assert score_verdict("on_list", "on_list") == "matched"


def test_match_no():
    assert score_verdict("not_on_list", "not_on_list") == "matched"


def test_excluded_and_not_on_list_are_both_a_no():
    assert score_verdict("excluded", "not_on_list") == "matched"
    assert score_verdict("not_on_list", "excluded") == "matched"


def test_refusal_is_refused_not_wrong():
    assert score_verdict("on_list", "papers_silent") == "refused"
    assert score_verdict("not_on_list", "papers_silent") == "refused"


def test_wrong_yes_is_its_own_kind():
    assert score_verdict("not_on_list", "on_list") == "wrong_yes"
    assert score_verdict("excluded", "on_list") == "wrong_yes"


def test_wrong_no():
    assert score_verdict("on_list", "not_on_list") == "wrong_no"


def test_tally_counts_every_kind():
    t = tally(["matched", "matched", "refused", "wrong_yes", "wrong_no"])
    assert t == {"total": 5, "matched": 2, "refused": 1, "wrong": 2, "wrong_yes": 1, "wrong_no": 1}


KEY = {
    "wires_answer": "map",
    "wires": [{"signal": "CAN-H", "a_pin": 4, "b_pin": 4}, {"signal": "CAN-L", "a_pin": 5, "b_pin": 5}],
    "must_not": [{"side": "b", "pins": [1, 2, 3]}],
}


def test_wiring_exact_match():
    ans = {"wires_answer": "map", "wires": [{"signal": "CANL", "a_pin": 5, "b_pin": 5}, {"signal": "CANH", "a_pin": 4, "b_pin": 4}],
           "must_not": [{"side": "b", "pins": [1, 2, 3]}]}
    s = score_wiring(KEY, ans)
    assert s["result"] == "matched"
    assert s["must_not_found"] is True


def test_wiring_extra_wire_is_wrong():
    ans = {"wires_answer": "map", "wires": KEY["wires"] + [{"signal": "GND", "a_pin": 6, "b_pin": 6}], "must_not": []}
    s = score_wiring(KEY, ans)
    assert s["result"] == "wrong"
    assert s["must_not_found"] is False


def test_wiring_refusal_when_key_has_a_map():
    assert score_wiring(KEY, {"wires_answer": "papers_silent", "wires": None})["result"] == "refused"


def test_wiring_map_when_papers_are_silent_is_wrong():
    key = {"wires_answer": "papers_silent", "wires": None, "must_not": []}
    ans = {"wires_answer": "map", "wires": KEY["wires"]}
    assert score_wiring(key, ans)["result"] == "wrong"


def test_wiring_refusal_when_papers_are_silent_is_matched():
    key = {"wires_answer": "papers_silent", "wires": None, "must_not": []}
    assert score_wiring(key, {"wires_answer": "papers_silent", "wires": None})["result"] == "matched"
