"""Found in our own test walk: an invented battery (Pylontech US9999 with Deye SUN-6K-SG04LP1-EU) showed, under "The maker's
list", a box with only the raw title text "SUN-(3-6)K-SG04LP1-EU;". The row picture could not be cut, since no row of
that list names the battery; the page then fell back to the raw words. With no picture and no cells the section is
left out: the answer above already says "This row does not name your battery"."""
from pathlib import Path

JS = (Path(__file__).resolve().parent.parent / "app" / "app.js").read_text(encoding="utf-8")


def test_no_raw_row_text_box():
    body = JS[JS.index("function rowEvidence(a)"):JS.index("function rowNotes(a)")]
    assert '<p class="quote">' not in body
    assert 'if (!rv.picture && !(rv.cells || []).length) return "";' in body
