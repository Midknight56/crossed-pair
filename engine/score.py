"""Scores answers against answers somebody else wrote: the makers' lists and the hand-made key.

Every answer lands in one kind: matched, refused, wrong_yes or wrong_no. Nothing is dropped.
A wrong yes (the app says a pair is on a list when it is not) is the worst kind and is counted on its own.
"""
from engine.schema import norm_signal

YES = {"on_list"}
NO = {"not_on_list", "excluded"}


def score_verdict(truth, answer):
    if answer == "papers_silent":
        return "refused"
    if (truth in YES) == (answer in YES):
        return "matched"
    return "wrong_yes" if answer in YES else "wrong_no"


def tally(rows):
    t = {"total": len(rows), "matched": 0, "refused": 0, "wrong": 0, "wrong_yes": 0, "wrong_no": 0}
    for r in rows:
        if r in ("wrong_yes", "wrong_no"):
            t["wrong"] += 1
        t[r] += 1
    return t


def _wire_set(wires):
    return {(norm_signal(w["signal"]), int(w["a_pin"]), int(w["b_pin"])) for w in wires or []}


def score_wiring(key, answer):
    """key and answer have wires_answer ("map" or "papers_silent") and wires. Pins must match exactly."""
    ans_map = answer.get("wires_answer") == "map" and answer.get("wires")
    must_not_key = {(m["side"], p) for m in key.get("must_not") or [] for p in m["pins"]}
    must_not_ans = {(m.get("side"), p) for m in answer.get("must_not") or [] for p in m.get("pins") or []}
    found = bool(must_not_key) and must_not_key <= must_not_ans
    if key.get("wires_answer") != "map":
        result = "wrong" if ans_map else "matched"
    elif not ans_map:
        result = "refused"
    else:
        result = "matched" if _wire_set(key["wires"]) == _wire_set(answer["wires"]) else "wrong"
    return {"result": result, "must_not_found": found}


def score_cable(key, answer):
    """The cable test (docs/CABLE-TEST-BAR.md). key: {"kind": "map", "can": {"CANH": (a, b), "CANL": (a, b)},
    "two_ports": side or None} or {"kind": "silent"}. Only CAN-H and CAN-L count; a ground wire is not scored."""
    from engine.schema import norm_signal
    kind = answer.get("wires_answer")
    if kind == "map" and answer.get("wires"):
        got = {(norm_signal(w.get("signal")), w.get("a_pin"), w.get("b_pin")) for w in answer["wires"]
               if "GND" not in norm_signal(w.get("signal"))}
        want = {(sig, a, b) for sig, (a, b) in (key.get("can") or {}).items()}
        return {"result": "right" if key["kind"] == "map" and got == want else "wrong"}
    if kind == "unsure":  # the two readings differ, or one is missing: no wire (engine/witness.py)
        return {"result": "right" if key["kind"] == "silent" else "refused"}
    for choice in ("port_choice", "paper_choice"):
        ch = answer.get(choice)
        if kind in ("choose_port", "choose_paper") and ch:
            if key["kind"] != "map":
                return {"result": "wrong"}
            i = 0 if ch["side"] == "a" else 1
            target = (key["can"]["CANH"][i], key["can"]["CANL"][i])
            options = ch.get("ports") or ch.get("papers") or []
            if target not in [(o.get("can_h"), o.get("can_l")) for o in options]:
                return {"result": "wrong"}  # every choice would be a wrong wire
            return {"result": "right" if key.get("two_ports") == ch["side"] else "refused"}
    if key["kind"] == "silent":
        said = str(answer.get("notes") or answer.get("reason") or "").strip()
        return {"result": "right" if said else "refused"}
    return {"result": "refused"}
