"""The left half of answer screen V2: the maker's whole row, the battery's own cell in words, every note.

    row_view(pair, list_ids, ref, judged) -> {"picture", "picture_parts", "printed", "typed", marks, "list", "date",
                                              "page", "battery_words", "notes"}

The row picture holds every column with its names; the phone gets it in two pieces, one under the other, so every
cell reads with no sideways scroll. Pictures go to data/raw/cuts/ (cut from the makers' papers).
"""
import hashlib
import json
import re

from engine import docs, rows as rows_mod
from engine.table import tables_of

CUTS = docs.RAW / "cuts"


def _cut(doc, page, heads, row, cols, stem):
    """(served path, letter height in px). A saved cut keeps its letter height in a file beside it."""
    path = CUTS / f"{stem}.png"
    side = CUTS / f"{stem}.json"
    if not path.exists() or not side.exists():
        from tools.cut_rows import cut_row  # only on the PC: the host gets the cut files made here
        CUTS.mkdir(parents=True, exist_ok=True)
        out = cut_row(doc, page, heads, row, cols, path)
        side.write_text(json.dumps({"letter_px": out.get("letter_px")}), encoding="utf-8")
    return "/cuts/" + path.name, json.loads(side.read_text(encoding="utf-8")).get("letter_px")


def seen_cells(t, heads, i, cols):
    """The row's [column name, text] pairs as its picture shows them: a cell whose words stand outside the row's own
    band (one tall cell shared with other rows, its words printed higher or lower) shows empty."""
    r = t["rows"][i]
    out = []
    for c in cols:
        x0, x1 = t["spans"][c]
        seen = any(x0 <= (w[0] + w[2]) / 2 <= x1 and r["y0"] <= (w[1] + w[3]) / 2 <= r["y1"] for w in t["words"])
        out.append([" ".join(" ".join(t["rows"][h]["cells"][c].split()) for h in heads).strip(),
                    " ".join(r["cells"][c].split()) if seen else ""])
    return out


def battery_words(j, model, cells=None):
    """What the row prints for the battery, in our words, from the code's reading of the row. cells: the row's
    [column name, text] pairs as its picture shows them (seen_cells); an empty Battery cell is one tall cell."""
    if j.get("cell") == "named":  # no count: each list joins its names its own way ("/", spaces, "Force L1")
        if any(re.search(r"\bbattery\b", h, re.I) and not v.strip() for h, v in cells or []):
            return f"This row shares one tall battery cell with other rows. That cell names {model}."
        return f"The battery cell of this row names {model}."
    if j.get("cell"):
        return f"The row prints {j.get('cell')} for {model}" + (f", and {j['setting']}." if j.get("setting") else ".")
    return ""


def _battery_row(doc, j):
    """(table number, row number) of the battery row that the code judged, for a list whose title names the inverters
    (Deye's list of other brands' batteries): the row the answer rests on, not the title line."""
    for k, t in enumerate(tables_of(doc)):
        if t["page"] != j.get("page"):
            continue
        for i, row in enumerate(t["rows"]):
            if " | ".join(" ".join(c.split()) for c in row["cells"]) == j.get("row"):
                return k, i
    raise LookupError("the judged row is not in a table of its page")


def row_view(pair, list_ids, ref, j):
    from engine.confirm import find_rows, list_meta
    found = find_rows(pair, list_ids)
    r = next((x for x in found["rows"] if x["ref"] == ref), None) or j["confirmed"]
    if "row" not in ref:  # a title line: the picture and the cells are of the battery row
        k, i = _battery_row(r.get("doc") or ref["doc"], j)
        ref = {"doc": ref["doc"], "page": j["page"], "table": k, "row": i}
        r = dict(r, doc=ref["doc"], page=j["page"])
    t = next(t for k, t in enumerate(tables_of(r["doc"])) if k == ref["table"])
    heads = rows_mod.head_rows(t)
    cols = list(range(len(t["spans"])))

    def blank(c):
        return t["spans"][c] is None or not any(t["rows"][i]["cells"][c].strip() for i in heads + [ref["row"]])
    while cols and blank(cols[-1]):
        cols.pop()
    stem = f"row2-{r['doc']}-{hashlib.sha256(json.dumps(ref, sort_keys=True).encode()).hexdigest()[:10]}"  # row2: with air
    half = (len(cols) + 1) // 2
    meta = list_meta([r["doc"]])[r["doc"]]
    try:
        whole, letter_px = _cut(r["doc"], r["page"], heads, ref["row"], cols, stem)
        parts = [_cut(r["doc"], r["page"], heads, ref["row"], part, f"{stem}-part{k}")[0]
                 for k, part in enumerate((cols[:half], cols[half:]), 1)]
    except Exception:  # noqa: BLE001  a row the host cannot cut: the page shows its cells with their names
        whole, letter_px, parts = None, None, []
    cells = [[" ".join(" ".join(t["rows"][h]["cells"][c].split()) for h in heads).strip(),
              " ".join(t["rows"][ref["row"]]["cells"][c].split())] for c in cols]
    return {"picture": whole, "letter_px": letter_px,
            "picture_parts": parts,
            "printed": r.get("printed"), "typed": r.get("typed"), "cell_printed": r.get("cell", r.get("printed")),
            **({"item": r["item"]} if r.get("item") else {}),
            "printed_marks": r.get("printed_marks", []), "typed_marks": r.get("typed_marks", []),
            "list": meta["title"], "date": meta["date"], "page": r["page"],
            "cells": cells,
            "battery_words": battery_words(j, pair["battery"]["model"], seen_cells(t, heads, ref["row"], cols)),
            "notes": [j["note"]] if j.get("note") else []}
