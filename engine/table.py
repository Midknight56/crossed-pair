"""Read the tables of a list PDF as a grid, in code.

PyMuPDF's find_tables() finds the cell boxes well, but its cell text can come out of order. So only
the boxes come from it; the words are put into each box by their position (get_text("words")).
A merged cell (a brand over several rows, a battery cell over a whole table) is filled into every
row it covers. Column names that stand only on an earlier page are carried over by x position.
"""
from functools import lru_cache

import pymupdf

from engine import docs


def _inside(word, box, pad=1.0):
    x0, y0, x1, y1 = box
    cx, cy = (word[0] + word[2]) / 2, (word[1] + word[3]) / 2
    return x0 - pad <= cx <= x1 + pad and y0 - pad <= cy <= y1 + pad


def _text_in(words, box):
    """The words in a box, line by line (a cell can hold several models, one a line)."""
    ws = sorted((w for w in words if _inside(w, box)), key=lambda w: (w[3], w[0]))
    lines, last = [], None
    for w in ws:
        if last is None or w[3] - last > 3:
            lines.append([])
        lines[-1].append(w)
        last = w[3]
    return "\n".join(" ".join(x[4] for x in sorted(line, key=lambda x: x[0])) for line in lines).strip()


def _grid(table, words):
    """Rows of cell texts, merged cells repeated, plus each column's x span."""
    ncol = table.col_count
    spans = [None] * ncol  # a column's own width: its narrowest cell (a title cell spans every column)
    for r in table.rows:
        for j, c in enumerate(r.cells):
            if c is not None and (spans[j] is None or c[2] - c[0] < spans[j][1] - spans[j][0]):
                spans[j] = (c[0], c[2])
    spans = [s or (0, 0) for s in spans]
    boxes = [c for c in table.cells if c is not None]
    rows = []
    for r in table.rows:
        own = [c for c in r.cells if c is not None]
        if not own:
            continue
        low = min(own, key=lambda c: c[3] - c[1])  # a merged cell can make the row's own box far too tall
        y0, y1 = low[1], low[3]
        y = (y0 + y1) / 2
        cells = []
        for j in range(ncol):
            c = r.cells[j]
            if c is None:
                x = (spans[j][0] + spans[j][1]) / 2
                hit = [b for b in boxes if b[0] - 1 <= x <= b[2] + 1 and b[1] - 1 <= y <= b[3] + 1]
                c = min(hit, key=lambda b: (b[2] - b[0]) * (b[3] - b[1])) if hit else None
            cells.append(_text_in(words, c) if c else "")
        rows.append({"cells": cells, "y0": y0, "y1": y1})
    return rows, spans


def _page_frame(bbox, page_rect, others):
    """pymupdf's table finder sometimes also returns the page's outer frame round the real table (Deye list 0133,
    page 2, seen 29 Dec 2026), depending on what ran before it in the process. A box over 80% of the page that holds
    another table found on the page is that frame, not a table."""
    x0, y0, x1, y1 = bbox
    px0, py0, px1, py1 = tuple(page_rect)
    big = (x1 - x0) * (y1 - y0) > 0.8 * (px1 - px0) * (py1 - py0)
    return big and any(x0 <= o[0] and y0 <= o[1] and o[2] <= x1 and o[3] <= y1 for o in others)


@lru_cache(maxsize=None)
def tables_of(doc_id):
    """Every table of a list: page, column spans, rows. Lists that are not PDF give []."""
    path = docs.RAW / docs.FILES[doc_id]
    if not str(path).lower().endswith(".pdf"):
        return []
    out = []
    with pymupdf.open(path) as d:
        for i, page in enumerate(d):
            words = page.get_text("words")
            found = page.find_tables().tables
            for t in found:
                if _page_frame(t.bbox, page.rect, [x.bbox for x in found if x is not t]):
                    continue
                rows, spans = _grid(t, words)
                out.append({"page": i + 1, "spans": spans, "rows": rows, "bbox": tuple(t.bbox), "words": words})
    return out
