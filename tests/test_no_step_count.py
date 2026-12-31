"""Found in our own test walk: "Step 1 of 2" never showed a step 2 (Yes went straight to the cable). The count is gone; the row
count stays, since the rows are real ("Your inverter · row 1 of 2")."""
import re
from pathlib import Path

JS = (Path(__file__).resolve().parent.parent / "app" / "app.js").read_text(encoding="utf-8")


def test_no_step_count_is_shown():
    assert not re.search(r"Step \d+ of \d+", JS)


def test_the_row_count_stays():
    assert '<p class="stepno">Your inverter${left > 1 ? ` · row 1 of ${left}` : ""}</p>' in JS
