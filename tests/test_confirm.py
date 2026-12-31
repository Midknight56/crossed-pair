"""The answer has a state "confirm the
name". The first call finds the rows in code (free) and returns the row picture, the two names and the marked
letters. A second call sends the person's answer. Only a "yes" to a row that was offered and may be confirmed
reaches the paid part. No row: "We did not find your inverter on this list." with the pages to read, no model call.
"""
import pytest

from engine import confirm as confirm_mod
from engine.serve import NO_TO_ROW_TEXT, NOT_FOUND_TEXT, Server

PAIR = {"id": "T1", "inverter": {"brand": "Deye", "model": "SUN-5K-SG04LP1-EU"},
        "battery": {"brand": "Pylontech", "model": "US3000C"}}
SAVED = {"T1": {"verdict": "on_list", "run": "live-20270101-120000"}}

ROW_A = {"ref": {"doc": "deye-0133", "page": 2, "table": 0, "row": 4}, "doc": "deye-0133", "page": 2,
         "row": "Pylontech | SUN-5K-SG04LP1-EU", "printed": "SUN-5K-SG04LP1-EU", "label": "prints",
         "typed": "SUN-5K-SG04LP1-EU", "kind": "same", "why": "the same name", "printed_marks": [],
         "typed_marks": [], "can_confirm": True, "strength": 3, "ratio": 1.0,
         "picture": "rows/deye-0133/p2-t0-r4.png", "columns": ["Brand", "Model"]}
ROW_B = dict(ROW_A, ref={"doc": "deye-0133", "page": 3, "table": 1, "row": 7}, page=3, printed="SUN-5K-SG03LP1-EU",
             kind="other_model", why="the list prints SG03, the nameplate SG04", printed_marks=[[8, 12]],
             typed_marks=[[8, 12]], can_confirm=False, picture="rows/deye-0133/p3-t1-r7.png")
ROW_C = dict(ROW_A, ref={"doc": "deye-0133", "page": 5, "table": 2, "row": 1}, page=5, printed="SUN-5K-SG04LP1",
             kind="words", why="only the list leaves out EU", picture="rows/deye-0133/p5-t2-r1.png")


class Clock:
    def __init__(self, t=1_800_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def finder(rows, found_by="code", pages=(1, 2)):
    def fn(pair):
        return {"found_by": found_by if rows else "none", "rows": [dict(r) for r in rows], "lists": ["deye-0133"],
                "pages": {"deye-0133": list(pages)}}
    return fn


def make(tmp_path, rows, calls=None, cost=0.02, **kw):
    kw.setdefault("public_first_day", None)
    kw.setdefault("public_last_day", None)

    def live(pair):
        raise AssertionError("the old one-step answer must not run when rows are confirmed")

    def confirmed(pair, row):
        if calls is not None:
            calls.append(row["ref"])
        return {"verdict": "on_list", "confirmed": row["ref"]}, cost

    return Server(tmp_path / "spend.jsonl", saved_runs=SAVED, live_fn=live, clock=Clock(), judge_code=None,
                  find_rows=finder(rows), confirm_fn=confirmed, **kw)


@pytest.fixture(autouse=True)
def no_cable_call(monkeypatch):
    """These tests are about the row part. The cable question (step 5) has its own tests in test_cable_flow.py."""
    monkeypatch.setattr(confirm_mod, "read_cable", lambda client, pair, link=None: {"wires_answer": "papers_silent",
                                                                                    "calls": []})


def spent(s):
    return s.ledger.spent_total()


# the first call: free, the rows to confirm

def test_first_call_returns_the_confirm_step_with_picture_names_and_marks_and_costs_nothing(tmp_path):
    calls = []
    s = make(tmp_path, [ROW_A, ROW_B], calls)
    out = s.answer("v", PAIR)
    assert out["state"] == "confirm_name" and out["mode"] == "confirm"
    assert out["question"] == "Is this your inverter?"
    a, b = out["rows"]
    for k in ("ref", "picture", "printed", "typed", "printed_marks", "typed_marks", "label", "kind", "why",
              "can_confirm", "columns", "page", "doc"):
        assert k in a
    assert "strength" not in a and "ratio" not in a  # inner scores stay on the server
    assert b["can_confirm"] is False and b["printed_marks"] == [[8, 12]]
    assert calls == [] and spent(s) == 0


def test_no_row_says_not_on_this_list_with_the_pages_to_read_and_no_model_call(tmp_path):
    calls = []
    s = make(tmp_path, [], calls)
    out = s.answer("v", PAIR)
    assert out["state"] == "not_found"
    # only Deye's own list (of batteries) was searched, so the battery is the box not found
    assert out["text"] == "We did not find your battery on this list." and out["side"] == "battery"
    assert NOT_FOUND_TEXT == "We did not find your inverter on this list."
    assert out["pages"] == {"deye-0133": [1, 2]}
    assert calls == [] and spent(s) == 0


def test_the_free_step_does_not_use_up_the_visitor_limit(tmp_path):
    s = make(tmp_path, [ROW_A], per_visitor_per_hour=1)
    for _ in range(5):
        assert s.answer("v", PAIR)["state"] == "confirm_name"
    out = s.answer("v", PAIR, confirm={"ref": ROW_A["ref"], "answer": "yes"})
    assert out["mode"] == "live"


def test_when_the_public_door_is_shut_the_first_call_gives_the_saved_run_not_a_question(tmp_path):
    import datetime as dt
    s = make(tmp_path, [ROW_A], public_first_day=dt.date(2027, 3, 11), public_last_day=dt.date(2027, 3, 24))
    out = s.answer("v", PAIR)
    assert out["mode"] == "saved" and "state" not in out


# the second call: the person's answer

def test_yes_to_an_offered_row_runs_the_paid_part_with_that_row_and_counts_the_money(tmp_path):
    calls = []
    s = make(tmp_path, [ROW_A, ROW_C], calls, cost=0.02)
    out = s.answer("v", PAIR, confirm={"ref": ROW_C["ref"], "answer": "yes"})
    assert out["mode"] == "live" and out["state"] == "answer"
    assert calls == [ROW_C["ref"]]
    assert out["answer"]["confirmed"] == ROW_C["ref"]
    assert spent(s) == pytest.approx(0.02)


def test_yes_to_a_row_that_was_not_offered_is_refused_for_free(tmp_path):
    calls = []
    s = make(tmp_path, [ROW_A], calls)
    out = s.answer("v", PAIR, confirm={"ref": dict(ROW_A["ref"], row=99), "answer": "yes"})
    assert out["state"] == "bad_confirm" and calls == [] and spent(s) == 0


def test_yes_to_a_row_whose_number_differs_is_refused_for_free(tmp_path):
    calls = []
    s = make(tmp_path, [ROW_A, ROW_B], calls)
    out = s.answer("v", PAIR, confirm={"ref": ROW_B["ref"], "answer": "yes"})
    assert out["state"] == "bad_confirm" and calls == [] and spent(s) == 0


def test_no_to_one_row_offers_the_rows_left_and_no_to_the_last_says_not_on_this_list(tmp_path):
    calls = []
    s = make(tmp_path, [ROW_A, ROW_C], calls)
    out = s.answer("v", PAIR, confirm={"ref": ROW_A["ref"], "answer": "no"})
    assert out["state"] == "confirm_name" and [r["ref"] for r in out["rows"]] == [ROW_C["ref"]]
    out = s.answer("v", PAIR, confirm={"ref": ROW_C["ref"], "answer": "no", "refused": [ROW_A["ref"]]})
    assert out["state"] == "not_found" and out["text"] == NO_TO_ROW_TEXT  # the person said no (found by a new user)
    assert calls == [] and spent(s) == 0


def test_rows_that_cannot_be_confirmed_do_not_count_as_rows_left(tmp_path):
    s = make(tmp_path, [ROW_A, ROW_B])
    out = s.answer("v", PAIR, confirm={"ref": ROW_A["ref"], "answer": "no"})
    assert out["state"] == "not_found"


def test_an_answer_that_is_not_yes_or_no_is_refused(tmp_path):
    s = make(tmp_path, [ROW_A])
    assert s.answer("v", PAIR, confirm={"ref": ROW_A["ref"], "answer": "maybe"})["state"] == "bad_confirm"
    assert s.answer("v", PAIR, confirm="yes")["state"] == "bad_confirm"


# the engine side of a confirmed row

class FakeJudge:
    def __init__(self, result):
        self.result = result

    def __call__(self, pair, list_ids, ref, offered=None):
        return dict(self.result, confirmed=dict(ROW_A))


def test_a_confirmed_row_the_code_reads_as_no_is_not_compatible_with_no_model_call(monkeypatch):
    monkeypatch.setattr(confirm_mod.rows, "judge", FakeJudge(
        {"kind": "no", "doc": "deye-0133", "page": 2, "row": ROW_A["row"], "cell": "x", "setting": None,
         "note": None, "why": "a no cell"}))

    class NoCalls:
        def chat(self, *a, **k):
            raise AssertionError("no model call for a no from the code")

    out = confirm_mod.answer_confirmed(NoCalls(), PAIR, ["deye-0133"], ROW_A["ref"])
    assert out["verdict"] == "excluded" and out["calls"] == []
    assert out["confirmed"]["ref"] == ROW_A["ref"]


def test_a_confirmed_row_with_no_battery_cell_is_cannot_tell(monkeypatch):
    monkeypatch.setattr(confirm_mod.rows, "judge", FakeJudge(
        {"kind": "none", "doc": "deye-0133", "page": 2, "row": ROW_A["row"], "cell": None, "setting": None,
         "note": None, "why": "this row does not name your battery (code check)"}))
    out = confirm_mod.answer_confirmed(object(), PAIR, ["deye-0133"], ROW_A["ref"])
    assert out["verdict"] == "papers_silent" and "page 2" in out["reason"] and out["calls"] == []


def test_a_confirmed_row_the_code_reads_as_yes_still_gets_the_notes_check(monkeypatch):
    monkeypatch.setattr(confirm_mod.rows, "judge", FakeJudge(
        {"kind": "yes", "doc": "deye-0133", "page": 2, "row": ROW_A["row"], "cell": "Y", "setting": "CAN",
         "note": None, "why": ""}))
    seen = {}

    def fake_notes(client, pair, answer, model=None):
        seen["evidence"] = answer["evidence"]
        return dict(answer, calls=[{"dollars": 0.001}], notes_reason="the list has no notes for single pairs")

    monkeypatch.setattr(confirm_mod.notes_mod, "notes_check", fake_notes)
    out = confirm_mod.answer_confirmed(object(), PAIR, ["deye-0133"], ROW_A["ref"])
    assert out["verdict"] == "on_list" and out["setting"] == "CAN"
    assert seen["evidence"][0]["quote"] == ROW_A["row"] and seen["evidence"][0]["by"] == "code"
    assert out["calls"] == [{"dollars": 0.001}]
