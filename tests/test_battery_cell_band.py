"""Found in the fourth outside check: beside the Pylontech row "Growatt | SPF 5000 ES / SPF 6000 ES PLUS" (list 2.38,
page 6) the picture showed an empty Battery cell, while the words said "The battery cell of this row names US3000C".
The battery cell there is one tall cell; its words stand far below this row, outside the row's picture. The test of the
last round looked only for an empty cell text, and the table reader fills a tall cell into every row it covers. Now the
words follow the picture: for every row of all 9 lists, "names" stands only when the battery words are inside the row's
own band, read straight from the PDF page."""
import pymupdf
import pytest

from engine import docs, rowview
from engine.table import tables_of
from tools.first_test import LISTS_BY_MAKER

LISTS = sorted({x for v in LISTS_BY_MAKER.values() for x in v})
SHARED = "This row shares one tall battery cell with other rows. That cell names US3000C."
OWN = "The battery cell of this row names US3000C."


def in_band(doc, page, x0, x1, y0, y1):
    """Words that the PDF page prints inside the box: our own check, not the table reader's."""
    with pymupdf.open(docs.doc_path(doc)) as pdf:
        ws = pdf[page - 1].get_text("words")
    return [w for w in ws if x0 <= (w[0] + w[2]) / 2 <= x1 and y0 <= (w[1] + w[3]) / 2 <= y1]


def rows_with_a_battery_column():
    for doc in LISTS:
        for k, t in enumerate(tables_of(doc)):
            from engine import rows as rows_mod
            heads = rows_mod.head_rows(t)
            for c in range(len(t["spans"])):
                head = " ".join(t["rows"][h]["cells"][c] for h in heads)
                if "battery" not in head.lower():
                    continue
                for i in range(len(t["rows"])):
                    if i in heads or not t["rows"][i]["cells"][c].strip():
                        continue
                    yield doc, k, t, heads, c, i


def test_the_sentence_agrees_with_the_picture_for_every_row():
    n, bad = 0, []
    for doc, k, t, heads, c, i in rows_with_a_battery_column():
        r = t["rows"][i]
        x0, x1 = t["spans"][c]
        seen = bool(in_band(doc, t["page"], x0, x1, r["y0"], r["y1"]))
        cells = rowview.seen_cells(t, heads, i, [c])
        said = rowview.battery_words({"cell": "named"}, "US3000C", cells)
        n += 1
        if said != (OWN if seen else SHARED):
            bad.append((doc, t["page"], i, said))
    assert n > 300 and not bad, (n, bad[:5])


def test_the_growatt_row_on_page_6_says_shared():
    from tools import dev_server
    s = dev_server.make_server()
    pair = {"id": "web", "inverter": {"brand": "Growatt", "model": "SPF 5000 ES"},
            "battery": {"brand": "Pylontech", "model": "US3000C"}}
    row = next(x for x in s.answer("t", pair)["rows"] if x.get("can_confirm"))
    a = s.answer("t", pair, confirm={"ref": row["ref"], "answer": "yes"})["answer"]
    assert a["row_view"]["battery_words"] == SHARED
