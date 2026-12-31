"""Cut a row of a maker's list out of its page picture, with the names of its columns above it.

Runs on this PC when the lists are prepared, never in the live app (docs/HOSTING.md: no pymupdf there).
The picture holds the columns from the first to the last asked for: the step asks only about the inverter's name,
so the drawings cut the brand and the model columns.

    python tools/cut_rows.py            # the three rows of the "Is this your inverter?" drawings
"""
import io
import sys
from pathlib import Path

import pymupdf as fitz
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import docs, table  # noqa: E402

DPI = 220
AIR = round(6 * DPI / 96)  # 6 px of air under the letters (6 screen px at full size)


def _letter_px(pg, t, row, cols):
    """How tall the row's capital letters stand in the picture, in pixels: 0.7 of the median word box (the box holds
    the letters' tails and the line's air). The page uses it to show the two pieces when letters would be small."""
    r = t["rows"][row]
    x0, x1 = t["spans"][cols[0]][0], t["spans"][cols[-1]][1]
    hs = sorted(w[3] - w[1] for w in pg.get_text("words") if w[1] >= r["y0"] - 1 and w[3] <= r["y1"] + 1
                and w[0] >= x0 - 1 and w[2] <= x1 + 1)
    return round(0.7 * hs[len(hs) // 2] * DPI / 72, 1) if hs else None


def cut_row(doc_id, page, header_rows, row, cols, out_path, pad=2.0, skip=()):
    """skip: columns whose cell in this row is merged with rows above or below ("Deye" printed once for
    many rows): left blank in the row strip, so no half letters show."""
    t = next(t for t in table.tables_of(doc_id) if t["page"] == page)
    pdf = fitz.open(docs.RAW / docs.FILES[doc_id])
    pg = pdf[page - 1]
    strips = []
    for k, (y0, y1) in enumerate([(t["rows"][header_rows[0]]["y0"], t["rows"][header_rows[-1]]["y1"]),
                                  (t["rows"][row]["y0"], t["rows"][row]["y1"])]):
        # one clip over the columns asked for: a column name printed across two columns stays whole
        x0, x1 = t["spans"][cols[0]][0], t["spans"][cols[-1]][1]
        pix = pg.get_pixmap(clip=fitz.Rect(x0 - pad, y0 + 0.5, x1 + pad, y1 - 0.5), dpi=DPI)
        im = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
        if k == 1:
            for j in skip:
                a, b = ((t["spans"][j][q] - x0 + pad) * DPI / 72 for q in (0, 1))
                im.paste((255, 255, 255), (int(a), 0, int(b) - 2, im.height))
        aired = Image.new("RGB", (im.width, im.height + AIR), "white")
        aired.paste(im, (0, 0))
        pieces = [aired]
        w, h = sum(p.width for p in pieces), max(p.height for p in pieces)
        strip = Image.new("RGB", (w, h), "white")
        x = 0
        for p in pieces:
            strip.paste(p, (x, 0))
            x += p.width
        strips.append(strip)
    gap = 10
    w = max(s.width for s in strips)
    img = Image.new("RGB", (w, sum(s.height for s in strips) + gap), (247, 243, 231))
    img.paste(strips[0], (0, 0))
    img.paste(strips[1], (0, strips[0].height + gap))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    letter_px = _letter_px(pg, t, row, cols)
    return {"letter_px": letter_px, "doc": doc_id, "page": page, "row": " | ".join(t["rows"][row]["cells"][j].replace("\n", " ") for j in cols),
            "columns": [" ".join(t["rows"][h]["cells"][j].replace("\n", " ") for h in header_rows) for j in cols],
            "file": out_path.name, "size": img.size}


CASES = {
    # the same name: the person typed what the list prints
    "same": ("pylontech-2.38", 6, [0, 1], 4, [0, 1]),
    # a word more on the nameplate: the list prints the family
    "extra": ("dyness-2026-07-15", 1, [0], 110, [1, 3]),
    # SG03 against SG04: another model, no yes
    "sg": ("byd-lvs-1.11", 2, [1], 12, [0, 1], (0,)),
}



# the three drawings of the step "Is this your inverter?" (layout B)
DRAW = {
    "same": {"inverter": ("Growatt", "SPF 5000 ES"), "battery": "Pylontech US5000", "printed": "SPF 5000 ES"},
    "extra": {"inverter": ("Victron Energy", "MultiPlus-II 48/5000"), "battery": "Dyness PowerBrick Pro",
              "printed": "Multiplus 48V Series"},
    "sg": {"inverter": ("Deye", "SUN-3K-SG03LP1-EU"), "battery": "BYD Battery-Box Premium LVS",
           "printed": "SUN-3K-SG04LP1-EU"},
}


def write_confirm_data(cut):
    """app/mockups/confirm-data.js: the names and the marked letters come from engine.names.name_diff."""
    import json
    from engine.names import name_diff
    lists = json.loads((ROOT / "data" / "lists.json").read_text(encoding="utf-8"))
    out = {}
    for name, d in DRAW.items():
        doc = cut[name]["doc"]
        brand, model = d["inverter"]
        diff = name_diff(d["printed"], model)
        out[name] = {"inverter": f"{brand} {model}", "battery": d["battery"], "brand": brand, "typed": model,
                     "printed": d["printed"], "row": cut[name]["row"], "picture": "rows/" + cut[name]["file"],
                     "list": lists[doc]["title"], "date": lists[doc]["date"], "page": cut[name]["page"], **diff}
    (ROOT / "app" / "mockups" / "confirm-data.js").write_text(
        "// Made by tools/cut_rows.py from real list rows and engine.names.name_diff. Mockups only.\n"
        "window.CONFIRM = " + json.dumps(out, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    cut = {}
    for name, (doc, page, head, row, cols, *skip) in CASES.items():
        cut[name] = cut_row(doc, page, head, row, cols, ROOT / "app" / "mockups" / "rows" / f"{name}.png",
                            skip=skip[0] if skip else ())
    for name, d in write_confirm_data(cut).items():
        print(name, d["kind"], "|", d["printed"], "|", d["typed"], "|", d["why"])
