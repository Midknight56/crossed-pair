"""Found in our own test walk: a row of a list that names batteries for one inverter (Deye's list of other brands'
batteries) shows its row picture, and its cells with their column names, never raw text with "|" between cells."""
from engine import rows
from engine.rowview import row_view
from tools.first_test import lists_for
from tools.rows_table import BLIND


def test_the_battery_row_gets_its_picture_and_labelled_cells():
    pair = BLIND[0]  # Deye SUN-6K-SG04LP1-EU with Pylontech US3000C
    ids = lists_for(pair)
    ref = rows.candidates(pair, ids)["rows"][0]["ref"]
    j = rows.judge(pair, ids, ref)
    j["confirmed"] = {}
    v = row_view(pair, ids, ref, j)
    assert v["picture"].startswith("/cuts/row2-deye-0133-")
    names = [c[0] for c in v["cells"]]
    values = [c[1] for c in v["cells"]]
    assert len(names) == 4 and all(names)
    assert "CAN" in values and "00" in values and any("US3000C" in x for x in values)
    assert not any("|" in x for x in values)
