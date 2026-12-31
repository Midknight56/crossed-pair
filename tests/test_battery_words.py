"""The battery cell in words. "The battery cell of this row lists US3000C, with 0 other batteries."
stood beside a cell that prints more than ten: the count split the cell by spaces only, and Deye's list joins its
names with "/" and keeps spaces inside a name ("Force L1"). Each list joins its names its own way, so the words give
no number: they say only that the cell names the battery, which the code checked. Every row of every held list."""
import re
from pathlib import Path

import pytest

from engine import docs, rowview
from engine.table import tables_of

LISTS = [d for d, f in docs.FILES.items() if f.startswith("lists/")]
DEYE_CELL = ("SUN-(3-6)K-SG04LP1-EU | PYLON | US2000B/US3000/US2000C/US3000C/ UP5000/US5000/Force L1/Force L2/ "
             "US2000D/US3000D/UF5000/Pelio_L_5.12/ FB-L-5.12/FB-L-5.12-EU/FB-L-16 | CAN | 00")


def test_nine_lists_are_held():
    assert len(LISTS) == 9


def test_the_deye_cell_of_the_blind_check_gets_no_false_count():
    w = rowview.battery_words({"cell": "named", "row": DEYE_CELL}, "US3000C")
    assert w == "The battery cell of this row names US3000C."


@pytest.mark.parametrize("doc", LISTS)
def test_no_row_of_any_list_gets_a_count(doc):
    n = 0
    for t in tables_of(doc):
        for r in t["rows"]:
            row = " | ".join(" ".join(c.split()) for c in r["cells"])
            w = rowview.battery_words({"cell": "named", "row": row}, "X1")
            assert w == "The battery cell of this row names X1." and not re.search(r"\d+ other", w)
            n += 1
    assert n > 0 or docs.is_text(doc)  # the Victron wiki is held as text: no table, no battery cell


def test_the_drawing_tool_uses_the_same_words():
    tool = Path(__file__).resolve().parent.parent / "tools" / "make_answer_drawings.py"
    if not tool.exists():
        pytest.skip("the drawing tool is a work tool, not in the public copy")
    body = tool.read_text(encoding="utf-8")
    assert "other batteries" not in body
