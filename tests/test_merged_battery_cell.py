"""Found in our own test walk: in Pylontech's list the row "Deye (Sunsynk) | SUN-SG04LP1 series" has an empty Battery cell,
since one tall cell covers it and the rows above (page 4). The picture showed the empty cell while the words said the
cell names the battery. The words now say that the cell above covers this row."""
from engine import rowview
from engine.table import tables_of

SAY = "This row shares one tall battery cell with other rows. That cell names US3000C."


def cells_of(doc, k, i):
    t = tables_of(doc)[k]
    return [[" ".join(t["rows"][0]["cells"][c].split()), " ".join(t["rows"][i]["cells"][c].split())]
            for c in range(len(t["rows"][i]["cells"]))]


def test_an_empty_merged_battery_cell_is_said():
    cells = cells_of("pylontech-2.38", 3, 34)
    assert ["Battery", ""] in cells
    assert rowview.battery_words({"cell": "named", "row": ""}, "US3000C", cells) == SAY


def test_a_filled_battery_cell_is_as_before():
    cells = cells_of("pylontech-2.38", 3, 2)
    assert rowview.battery_words({"cell": "named", "row": ""}, "US3000C", cells) == \
        "The battery cell of this row names US3000C."


def test_row_view_passes_its_cells():
    import inspect
    assert "seen_cells(t, heads, ref[\"row\"], cols)" in inspect.getsource(rowview.row_view)
