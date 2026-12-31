"""Cut every row picture the step "Is this your inverter?" can show, on this computer, after tools/fetch_papers.py.
The hosted app has no pymupdf: it only reads these files.

Each picture is named as engine.rows._picture names it, under data/raw/rows/ (git ignores data/raw: they are
pieces of the makers' papers). A row: the names of its columns above it, then the row, over the inverter's columns.
A column (lists with one column per inverter): from the brand cell down to the type cell. A title (lists whose
title names the inverters): the top of the title page, down to its first table.

    python tools/cut_all_rows.py             # all lists
    python tools/cut_all_rows.py deye-0133   # one list
"""
import io
import sys
from pathlib import Path

import pymupdf as fitz
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import docs, proof, rows as rows_mod  # noqa: E402
from engine.names import compact  # noqa: E402
from engine.table import tables_of  # noqa: E402

DPI = 220
OUT = ROOT / "data" / "raw" / "rows"
GAP = 10
BACK = (247, 243, 231)  # the paper colour of the drawings (docs/LOOKS.md)


def _clip(pg, x0, y0, x1, y1, pad=2.0):
    pix = pg.get_pixmap(clip=fitz.Rect(x0 - pad, y0 + 0.5, x1 + pad, y1 - 0.5), dpi=DPI)
    return Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")


def _stack(parts):
    w = max(p.width for p in parts)
    img = Image.new("RGB", (w, sum(p.height for p in parts) + GAP * (len(parts) - 1)), BACK)
    y = 0
    for p in parts:
        img.paste(p, (0, y))
        y += p.height + GAP
    return img


def _title_pictures(pdf, doc_id, sp):
    """One picture for each line of the title that names a model: the heading of its block above it (such as
    "Single Phase LV Hybrid Inverter:"), then the line. {line number: picture}."""
    tp = (sp.get("title_pages") or [1])[0]
    page = pdf[tp - 1]
    lines = rows_mod.title_lines(proof._title_text(doc_id, sp))
    words = page.get_text("words")
    out = {}
    for q, ln in enumerate(lines):
        if not proof.entries(ln):
            continue
        key = compact(ln.rstrip(";；"))
        hit = next((w for w in words if compact(w[4].rstrip(";；")) == key), None)
        if hit is None:
            continue
        def line_of(w):  # the words of w's line in the same block (column) as the model line: no gap over 20 pt
            got = sorted((v for v in words if abs(v[1] - w[1]) < 2 and v[0] >= hit[0] - 30), key=lambda v: v[0])
            out = got[:1]
            for v in got[1:]:
                if v[0] - out[-1][2] > 20:
                    break
                out.append(v)
            return out
        heads = [w for w in words if w[4].endswith(":") and w[3] <= hit[1]
                 and abs(min(v[0] for v in line_of(w) or [w]) - hit[0]) < 30]
        parts = []
        if heads:
            h = max(heads, key=lambda w: w[1])
            hl = line_of(h)
            parts.append(_clip(page, min(w[0] for w in hl) - 4, h[1] - 1, max(w[2] for w in hl) + 4, h[3] + 1))
        parts.append(_clip(page, hit[0] - 4, hit[1] - 1, hit[2] + 4, hit[3] + 1))
        out[q] = _stack(parts)
    return out


def _cols(sp, ncol):
    if sp.get("model_anywhere"):
        return 0, ncol - 1
    b, m = sp.get("inverter_cols", (0, 1))
    return min(b, m), max(b, m)


def cut_list(doc_id):
    sp = proof.spec(doc_id)
    if not sp or docs.is_text(doc_id):
        return 0
    pdf = fitz.open(docs.RAW / docs.FILES[doc_id])
    pages = set(sp.get("pages") or [])
    n = 0
    for k, t in enumerate(tables_of(doc_id)):
        if pages and t["page"] not in pages:
            continue
        pg = pdf[t["page"] - 1]
        rows = t["rows"]
        if sp["shape"] == "battery_rows":
            if n == 0:  # the title names the inverters: one picture a line
                for q, img in _title_pictures(pdf, doc_id, sp).items():
                    out = OUT / rows_mod._picture(doc_id, {"page": t["page"], "title": True, "line": q}).split("/", 1)[1]
                    out.parent.mkdir(parents=True, exist_ok=True)
                    img.save(out)
                    n += 1
            continue
        if sp["shape"] == "inverter_columns":
            hb, ht = sp["brand_row"], sp["type_row"]
            if len(rows) <= max(hb, ht):
                continue
            for j, span in enumerate(t["spans"]):
                if span is None:
                    continue
                img = _clip(pg, span[0], rows[hb]["y0"], span[1], rows[ht]["y1"])
                out = OUT / rows_mod._picture(doc_id, {"page": t["page"], "table": k, "col": j}).split("/", 1)[1]
                out.parent.mkdir(parents=True, exist_ok=True)
                img.save(out)
                n += 1
            continue
        heads = rows_mod.head_rows(t)
        if sp.get("model_anywhere"):
            # BYD prints the model in the first cell with letters, and the names of the columns only on the
            # first page of each table: the row's model cell alone; the page shows the column names as text
            for i, r in enumerate(rows):
                if proof._is_header(r):
                    continue
                j = next((j for j, c in enumerate(r["cells"]) if any(ch.isalpha() for ch in c)
                          and t["spans"][j] is not None), None)
                if j is None:
                    continue
                img = _clip(pg, t["spans"][j][0], r["y0"], t["spans"][j][1], r["y1"])
                out = OUT / rows_mod._picture(doc_id, {"page": t["page"], "table": k, "row": i}).split("/", 1)[1]
                out.parent.mkdir(parents=True, exist_ok=True)
                img.save(out)
                n += 1
            continue
        c0, c1 = _cols(sp, len(t["spans"]))
        if t["spans"][c0] is None or t["spans"][c1] is None:
            continue
        x0, x1 = t["spans"][c0][0], t["spans"][c1][1]
        hy0, hy1 = rows[heads[0]]["y0"], rows[heads[-1]]["y1"]
        # a head cell can reach further left than the column's narrowest cell ("Inverter Brand" over two)
        left = [w[0] for w in t["words"] if hy0 <= w[1] and w[3] <= hy1 and x0 - 60 <= w[0] < x0]
        x0 = min([x0] + [a - 3 for a in left])
        head = _clip(pg, x0, hy0, x1, hy1)
        for i, r in enumerate(rows):
            if i in heads:
                continue
            img = _stack([head, _clip(pg, x0, r["y0"], x1, r["y1"])])
            ref = {"page": t["page"], "table": k, "row": i}
            out = OUT / rows_mod._picture(doc_id, ref).split("/", 1)[1]
            out.parent.mkdir(parents=True, exist_ok=True)
            img.save(out)
            mc = sp.get("inverter_cols", (0, 1))[1]  # the phone picture: the model cell alone
            if t["spans"][mc] is not None:
                a, b = t["spans"][mc]
                ws = [w for w in t["words"] if a <= w[0] and w[2] <= b + 1 and r["y0"] <= w[1] and w[3] <= r["y1"] + 1]
                if ws:  # the printed words only, so a wide cell with a short name still prints big on a phone
                    a, b = max(a, min(w[0] for w in ws) - 6), min(b, max(w[2] for w in ws) + 6)
                cell = _clip(pg, a, r["y0"], b, r["y1"])
                cell.save(OUT / rows_mod._picture_phone(doc_id, ref, sp).split("/", 1)[1])
            n += 1
    return n


def main():
    ids = sys.argv[1:] or [d for d in docs.FILES if proof.spec(d)]
    total = 0
    for d in ids:
        if not (docs.RAW / docs.FILES[d]).exists():
            print(d, "not on this PC")
            continue
        n = cut_list(d)
        total += n
        print(d, n, "pictures")
    size = sum(p.stat().st_size for p in OUT.rglob("*.png"))
    print(f"{total} pictures, {size / 1e6:.1f} MB in {OUT}")


if __name__ == "__main__":
    main()
