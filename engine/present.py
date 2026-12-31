"""The answer screen V2. The server builds the view; the page only draws it.

    cable_view(cable, pair) -> {"kind": "map" | "silent" | "no_manual" | "not_drawn" | "choose_port" | "choose_paper", ...}

A choice (two ports in one paper, rule A; two papers for one name, rule B) comes with one ready view per option,
made by code from the pin tables already read, so a tap costs no second model call.
"""
import hashlib
import json
import re
from pathlib import Path

from engine import docs
from engine.schema import norm_signal, wires_for_port

SIDE = {"a": "Inverter", "b": "Battery"}
BOX = {"a": "inverter", "b": "battery"}
SIGNAL_WORDS = {"CANH": "CAN high", "CANL": "CAN low"}
CUTS = docs.RAW / "cuts"
# Pin tables printed as pictures have no text to find. Their boxes, in points, were measured by eye
# (tools/cut_pin_tables.py). Any other picture table shows the whole page.
PICTURE_BOXES = {("deye-se-g5.1-pro-b", 10): (36, 70, 504, 262), ("deye-se-g10.2", 21): (40, 190, 370, 320)}  # cut from the makers' papers, so git ignores them as it ignores the papers


# a human title for every paper that has no maker and model in
# data/manuals.json, written from the paper's own cover. The makers' lists (data/lists.json holds their full titles):
COVER_TITLES = {
    "deye-0133": "Deye approved battery list",            # "Approved Battery list ... We Deye hereby authorize"
    "deye-0002": "Deye compatible inverter list",         # "Compatible Inverter list Version: DY-LV48-0002"
    "pylontech-2.38": "Pylontech compatibility list, version 2.38",  # "Compatibility List of Pylontech ESS ... Ver.2.38"
    "solax-2026-11-26": "SolaX compatible inverter list",  # SolaX letter, "Date Issued ... 2026/11/26"
    "victron-wiki": "Victron Energy battery compatibility list",  # web page "Battery Compatibility"
    "dyness-2026-07-15": "Dyness compatible inverter list, July 2026",  # "Last updated: 15/07/2026"
    "dyness-2024-02-22": "Dyness compatible list, February 2024",       # "Compatible List of Dyness LV 2024.2.22"
    "byd-lvs-1.11": "BYD Battery-Box Premium LVS configuration list, version 1.11",
    "byd-hvb-1.6": "BYD Battery-Box HVB, HVM and HVS inverter list, version 1.6",
    # practice manuals: "LXP HYBRID INVERTER USER MANUAL ... LXP 3K/3.6K/4K/4.6K/5K/6K"; "HVS&HVM Operating Manual"
    "luxpower-lxp-3-6k": "Luxpower LXP 3K to 6K Hybrid manual",
    "byd-hvs-hvm": "BYD Battery-Box HVS and HVM manual",
    # a manual that covers more than one model: its title names each, so the typed model is in it
    "growatt-spf-3500-5000-es": "Growatt SPF 3500 ES and SPF 5000 ES manual",  # cover: "SPF 3500 ES SPF 5000 ES"
    "sma-sunny-island-6.0h": "SMA Sunny Island 4.4M, 6.0H and 8.0H manual",  # cover: "SUNNY ISLAND 4.4M / 6.0H / 8.0H"
    "felicity-ivem-lv": "Felicity Solar IVEM-LV series manual (IVEM3024-LV, IVEM3048-LV, IVEM5048-LV)",  # cover: "IVEM-LV Series"
    "byd-lvs-bmu-1.2": "BYD Battery-Box Premium LV (LVS and LVL) BMU manual",  # cover: "Battery-Box Premium LV BMU"
}


def manual_link(doc, page=None):
    """The address of a manual as data/manuals.json holds it, at the page for a PDF; only an address that answered
    (tools/check_links.py writes data/link_ok.json). None for a list, a person's file, or an address that did not."""
    path = docs.ROOT / "data" / "link_ok.json"
    links = json.loads(path.read_text(encoding="utf-8")).get("links", {}) if path.exists() else {}
    got = links.get(doc) if doc else None
    if not got:
        return None
    return got["url"] + (f"#page={int(page)}" if got.get("pdf") and page else "")


def _link(doc, page=None):
    url = manual_link(doc, page)
    return {"link": url} if url else {}


def doc_title(doc):
    if not doc:
        return ""
    if doc in COVER_TITLES:
        return COVER_TITLES[doc]
    path = docs.ROOT / "data" / "manuals.json"
    meta = json.loads(path.read_text(encoding="utf-8")).get(doc, {}) if path.exists() else {}
    if not meta:
        return doc
    model = str(meta.get("model", "")).split(" (")[0].split(",")[0].strip()
    title = f"{meta.get('maker', '')} {model}".strip()
    # "cables manual manual" stood on screen; a model that ends in "manual" gets no second one
    return title if title.lower().endswith("manual") else f"{title} manual"


from engine.table import _page_frame  # noqa: E402  (the page's outer frame is not a table: engine/table.py)


def _box(pg, labels, every_hit):
    """The cut on one page: the labels' table with room for its head, widened so no printed line is cut at a side
   . Whole page when nothing fits."""
    import itertools
    import pymupdf
    full = pg.rect
    hits = {t: pg.search_for(t) for t, _ in labels if t and len(t) >= 3}
    groups = [hits[t] for t, used in labels if used and hits.get(t)]
    best = None
    if groups and every_hit:  # two layouts of one port: every table that holds the labels
        best = pymupdf.Rect(groups[0][0])
        for g in groups:
            for r in g:
                best |= r
    elif groups:  # the smallest box that holds one hit of each used label: one table, not every table on the page
        for combo in itertools.islice(itertools.product(*groups), 500):
            box = pymupdf.Rect(combo[0])
            for r in combo[1:]:
                box |= r
            if best is None or box.get_area() < best.get_area() - 1.0:  # equal ones: the first table wins
                best = box
    if best is None:
        return full, hits
    box = pymupdf.Rect(best.x0 - 60, best.y0 - 140, best.x1 + 60, best.y1 + 70) & full
    try:  # a ruled table that holds the labels is the cut itself: no paragraph around it (point 5, phone 390)
        found = pg.find_tables().tables
        frame = next((pymupdf.Rect(t.bbox) for t in found if pymupdf.Rect(t.bbox).contains(best)
                      and not _page_frame(t.bbox, full, [x.bbox for x in found if x is not t])), None)
    except Exception:  # noqa: BLE001  pymupdf's table finder fails on some pages; the box above stands then
        frame = None
    if frame is not None:
        box = pymupdf.Rect(frame.x0 - 6, frame.y0 - 2, frame.x1 + 6, frame.y1 + 2) & full  # 2 pt: no half line above
        for ln in (pymupdf.Rect(x["bbox"]) for blk in pg.get_text("dict")["blocks"] for x in blk.get("lines", [])):
            if (ln.y0 + ln.y1) / 2 < frame.y0 and ln.y1 > box.y0 and ln.x1 > box.x0 and ln.x0 < box.x1:
                box.y0 = min(ln.y1 + 0.5, frame.y0)  # a line above the frame stays out whole
    box = _whole_pin_column(pg, box) & full  # Discover stopped at pin 7
    if box.height >= 0.6 * full.height:
        return full, hits
    lines = [pymupdf.Rect(ln["bbox"]) for blk in pg.get_text("dict")["blocks"] for ln in blk.get("lines", [])]
    for _ in range(6):  # a line whose middle stands in the box comes in whole
        grown = pymupdf.Rect(box)
        for r in lines:
            if box.y0 < (r.y0 + r.y1) / 2 < box.y1 and r.x1 > box.x0 and r.x0 < box.x1:
                grown |= pymupdf.Rect(r.x0 - 4, box.y0, r.x1 + 4, box.y1)
        grown &= full
        if grown == box:
            break
        box = grown
    return box, hits


def _whole_pin_column(pg, box):
    """A cut of a pin table holds all its rows: the column of lone pin numbers (1, 2, 3 ...) that stands in the box
    is followed up and down while the next number comes, and the box grows to hold it whole."""
    import pymupdf
    nums = []
    for blk in pg.get_text("dict")["blocks"]:
        for ln in blk.get("lines", []):
            t = "".join(sp["text"] for sp in ln["spans"]).strip()
            if re.fullmatch(r"[0-9]{1,2}", t):
                nums.append((int(t), pymupdf.Rect(ln["bbox"])))
    inside = [(n, r) for n, r in nums if box.contains(r)]
    if len(inside) < 2:
        return box
    x0 = inside[0][1].x0
    col = sorted([(n, r) for n, r in nums if abs(r.x0 - x0) < 6], key=lambda nr: nr[1].y0)
    start = next(i for i, (n, r) in enumerate(col) if box.contains(r))
    lo = hi = start
    while lo > 0 and col[lo - 1][0] == col[lo][0] - 1:
        lo -= 1
    while hi + 1 < len(col) and col[hi + 1][0] == col[hi][0] + 1:
        hi += 1
    out = pymupdf.Rect(box)
    out.y0 = min(out.y0, col[lo][1].y0 - 4)
    out.y1 = max(out.y1, col[hi][1].y1 + 4)
    return out


_PIN_WORD = re.compile(r"^(?:pin|pin\.|no\.?)?\s*0?([1-9][0-9]?)$", re.I)


def _pin_rows(words):
    """{pin: (y0, y1, x1)} for the column of lone pin numbers ("5", "Pin5", "PIN 5") that holds the longest run of
    numbers in order; {} when the page has none."""
    lines = {}
    for w in words:  # words of one printed line, kept apart by their block and line numbers
        lines.setdefault((w[5], w[6]), []).append(w)
    cands = []
    for ws in lines.values():
        ws = sorted(ws, key=lambda w: w[0])
        for i in range(len(ws)):
            for k in (1, 2):  # "Pin5" or "Pin 5"
                part = ws[i:i + k]
                if len(part) < k:
                    continue
                m = _PIN_WORD.match(" ".join(x[4] for x in part))
                if m:
                    cands.append((int(m.group(1)), part[0][0], part[0][1], part[-1][3], part[-1][2]))
    best = {}
    for _, x0, *_rest in cands:
        col = sorted((c for c in cands if abs(c[1] - x0) < 6), key=lambda c: c[2])
        run, cur = {}, {}
        for c in col:
            if cur and c[0] != max(cur) + 1:
                if len(cur) > len(run):
                    run = cur
                cur = {}
            cur[c[0]] = (c[2], c[3], c[4])
        if len(cur) > len(run):
            run = cur
        if len(run) > len(best):
            best = run
    return best if len(best) >= 2 else {}


def _port_column(words, rows, port):
    """(x0, x1) of the column under the port's printed name, when the table prints two or more port names on one line
    just above its first pin row (Pylontech: "A/CAN", "B/RS485"); None otherwise."""
    if not rows or not port:
        return None
    top = min(y0 for y0, _, _ in rows.values())
    pin_x1 = max(x1 for _, _, x1 in rows.values())
    lines = {}  # by height on the page: the cells of a table row are often separate text blocks
    for w in words:
        if top - 40 <= w[3] <= top + 1 and w[0] >= pin_x1 - 2:
            lines.setdefault(round((w[1] + w[3]) / 4), []).append(w)
    want = _squash(port)
    for ws in lines.values():
        ws = sorted(ws, key=lambda w: w[0])
        groups = []
        for w in ws:
            if groups and w[0] - groups[-1][-1][2] < 12:
                groups[-1].append(w)
            else:
                groups.append([w])
        if len(groups) < 2:
            continue
        for i, g in enumerate(groups):
            if _squash(" ".join(w[4] for w in g)) == want:
                right = groups[i + 1][0][0] - 2 if i + 1 < len(groups) else 10 ** 6
                return (g[0][0] - 6, right)
    return None


def cell_boxes(doc, page, port, pins):
    """In a table with columns for two or more ports: {pin: {"box": (x0, y0, x1, y1) in points, "printed": the words}}
    for each pin of pins, in the column of the port. A pin whose cell is not found is left out: no ring there.
    None for any other table: its rings stay where its labels are printed."""
    import pymupdf
    try:
        if not doc or not page or docs.is_text(doc) or not docs.doc_path(doc).is_file():
            return None
        with pymupdf.open(docs.doc_path(doc)) as d:
            words = [tuple(w) for w in d[page - 1].get_text("words")]
    except (KeyError, OSError, IndexError, RuntimeError):  # a paper we do not hold, or a page it does not have
        return None
    rows = _pin_rows(words)
    col = _port_column(words, rows, port)
    if col is None:
        return None
    out = {}
    for pin, label in pins.items():
        if int(pin) not in rows:
            continue
        y0, y1, _ = rows[int(pin)]
        g = sorted((w for w in words if col[0] <= w[0] < col[1] and y0 - 3 <= (w[1] + w[3]) / 2 <= y1 + 3),
                   key=lambda w: w[0])
        if not g:
            continue
        if len(g) > 1 and "(" in " ".join(w[4] for w in g):  # "CAN-H (single group)": the name is ringed, as before
            g = [w for w in g[:next(i for i, w in enumerate(g) if w[4].startswith("("))]] or g
        out[int(pin)] = {"box": (min(w[0] for w in g), min(w[1] for w in g), max(w[2] for w in g), max(w[3] for w in g)),
                         "printed": " ".join(w[4] for w in g)}
    return out


def printed_notes(doc, page, port, pins):
    """One line for each ringed cell whose letters differ from the name we use: 'The page prints "CAH-L" for pin 5.'"""
    out, by_pin = [], {int(k): v for k, v in pins.items()}
    for pin, c in sorted((cell_boxes(doc, page, port, pins) or {}).items()):
        if _squash(c["printed"]) != _squash(by_pin[pin]) and norm_signal(by_pin[pin]) in ("CANH", "CANL"):
            out.append(f'The page prints "{c["printed"]}" for pin {pin}.')
    return out


def cut_box(doc, page, labels, every_hit=False):
    """The rectangle of the page pin_cut cuts (for tests and the page's own measures)."""
    import pymupdf
    with pymupdf.open(docs.doc_path(doc)) as d:
        return _box(d[page - 1], labels, every_hit)[0]


def cut_info(path):
    """What a cut holds: {"letter_pt": letter height in points (0.7 x the median printed size), "width_pt": width}."""
    if not path:
        return None
    side = CUTS / (Path(path).stem + ".json")
    return json.loads(side.read_text(encoding="utf-8")) if side.exists() else None


def cut_name(doc, page, labels, every_hit=False, cells=None):
    """The file name of a pin cut: the same on the PC and on the host (host/boot.py looks for it in the pack)."""
    extra = (["every"] if every_hit else []) + ([["cells", cells[0], sorted([int(k), v] for k, v in cells[1].items())]]
                                                 if cells else [])
    key = hashlib.sha256(json.dumps([doc, page, labels, "box8"] + extra).encode()).hexdigest()[:10]
    return f"{doc}-p{page}-{key}.png"


def _word_boxes(words, want):
    """The boxes of the words, or of two words side by side on one line, whose letters are one of want."""
    import pymupdf
    out = []
    for i, w in enumerate(words):
        if _squash(w[4]) in want:
            out.append(pymupdf.Rect(w[:4]))
        elif i + 1 < len(words) and tuple(words[i + 1][5:7]) == tuple(w[5:7]) and _squash(w[4] + words[i + 1][4]) in want:
            out.append(pymupdf.Rect(w[:4]) | pymupdf.Rect(words[i + 1][:4]))
    return out


def pin_cut(doc, page, labels, every_hit=False, cells=None):
    """A picture of the pin table on the maker's page, the used labels boxed in orange. labels: [(text, used)].
    cells: (port name, {pin: label}): then the rings mark the cells of those pins in that port's column
    (cell_boxes), never the same words elsewhere on the page, and a cell that is not found gets no ring.
    Returns the served path, or None for a text page. A table the text layer cannot find gives the whole page.
    A sidecar <name>.json holds cut_info."""
    if not doc or not page or docs.is_text(doc):
        return None
    import pymupdf
    from PIL import Image, ImageDraw
    name = cut_name(doc, page, labels, every_hit, cells)
    out = CUTS / name
    if out.exists() and (CUTS / f"{out.stem}.json").exists() and "rings" in json.loads(
            (CUTS / f"{out.stem}.json").read_text(encoding="utf-8")):  # an older cut kept no ring count: made again
        return "/cuts/" + name
    CUTS.mkdir(parents=True, exist_ok=True)
    with pymupdf.open(docs.doc_path(doc)) as d:
        pg = d[page - 1]
        full = pg.rect
        clip, hits = _box(pg, labels, every_hit)
        if clip == full and (doc, page) in PICTURE_BOXES:
            clip = pymupdf.Rect(*PICTURE_BOXES[(doc, page)])
        dpi = 150 if clip != full else 90
        pix = pg.get_pixmap(dpi=dpi, clip=clip)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        s = dpi / 72
        draw = ImageDraw.Draw(img)
        boxes = cell_boxes(doc, page, cells[0], cells[1]) if cells else None
        rings = ([pymupdf.Rect(c["box"]) for c in boxes.values()] if boxes is not None else
                 [h for t, used in labels if used for h in hits.get(t, [])])
        rings = [h for h in rings if h.intersects(clip)]
        if not rings:  # "CAN H" printed as two words, or a table printed as a picture (its scanner words hold the boxes)
            want = {_squash(t) for t, used in labels if used and t}
            for words in (pg.get_text("words"), docs.ocr_words(doc, page)):
                rings = [r for r in _word_boxes(words, want) if r.intersects(clip)]
                if rings:
                    break
        for r in rings:
            draw.rectangle([(r.x0 - clip.x0) * s - 4, (r.y0 - clip.y0) * s - 3, (r.x1 - clip.x0) * s + 4,
                            (r.y1 - clip.y0) * s + 3], outline=(232, 121, 43), width=4)
        img.save(out)
        sizes = sorted(sp["size"] for blk in pg.get_text("dict")["blocks"] for ln in blk.get("lines", [])
                       for sp in ln["spans"] if pymupdf.Rect(sp["bbox"]).intersects(clip) and sp["text"].strip())
        letter = 0.7 * sizes[len(sizes) // 2] if sizes else 0
        side = {"letter_pt": round(letter, 2), "width_pt": round(clip.width, 1), "rings": len(rings)}
        if clip == full:  # the app shows a whole page whole, never cropped in a card
            side["whole"] = True
        (CUTS / f"{out.stem}.json").write_text(json.dumps(side),
                                               encoding="utf-8")
    return "/cuts/" + name


SHORT = {"CANH": "CAN-H", "CANL": "CAN-L", "RS485A": "485-A", "RS485B": "485-B", "GND": "GND", "CANGND": "CAN-GND",
         "GND485": "GND"}


def short_label(label):
    """The plug has room for about 7 letters a pin. The paper cut beside it keeps the printed words."""
    lab = str(label).strip()
    sig = norm_signal(lab)
    if sig in SHORT:
        return SHORT[sig]
    if "GND" in sig:
        return "GND"
    return lab if len(lab) <= 7 else lab[:6] + "…"


DASHES = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\u00ad"


def _squash(text):
    t = str(text).upper()
    for d in DASHES:
        t = t.replace(d, "-")
    return "".join(ch for ch in t if ch not in " -_/.:")


def _can_keys(labels):
    """The squashed CAN-H and CAN-L labels of a port, by our own rule; the paper's usual spellings when it has none."""
    keys = [_squash(lab) for lab in labels if norm_signal(lab) in ("CANH", "CANL")]
    return keys or None


def _holds(text, keys):
    t = _squash(text)
    if keys:
        return all(k in t for k in keys)
    return all(any(_squash(w) in t for w in words) for words in CAN_WORDS)


def _prints_number(doc, page, number):
    """True when file page `page` prints `number` (as 9 or 09) at its head or foot (top or bottom tenth)."""
    import pymupdf
    with pymupdf.open(docs.doc_path(doc)) as d:
        pg = d[page - 1]
        h = pg.rect.height
        return any(w[4].isdigit() and int(w[4]) == number and (w[3] < h * 0.1 or w[1] > h * 0.9)
                   for w in pg.get_text("words"))


def true_page(doc, page, labels):
    """(page, pages that hold the labels). A named page with text but none of
    the port's CAN labels is the paper's printed number, not the file page: the file page that prints that number at
    its head or foot and holds the labels is shown. Exactly one: that page. None or more: no page (None). A page with
    no text (a scan), a text paper or a page that holds the labels stays as it is. The labels are looked for in the
    page's text and in the words the free picture reader found on it, so a table printed as a picture stays."""
    if not doc or not page or not _has_page(doc):
        return page, []
    try:
        if len(str(docs.page_texts(doc).get(page, "")).split()) < 20:
            return page, []
        texts = {n: str(t) for n, t in (docs.search_texts(doc) or {}).items()}
    except Exception:  # noqa: BLE001  a paper this PC or host cannot read keeps its page
        return page, []
    keys = _can_keys(labels)
    if _holds(texts.get(page, ""), keys):
        return page, []
    hits = [n for n, t in sorted(texts.items()) if n != page and _holds(t, keys) and _prints_number(doc, n, page)]
    return (hits[0] if len(hits) == 1 else None), hits


def _true_port(port):
    """The port with its page made true (true_page); the pins and their labels never change."""
    if not port:
        return port
    page, hits = true_page(port["doc"], port["page"], list((port.get("pins") or {}).values()))
    if page == port["page"]:
        return port
    return dict(port, page=page, seen_on=hits)


def _printed(port):
    """Only the pins whose name stands on that page (text layer or the free reader), as a word or up to three
    neighbour words; every kind of hyphen is the same. A dash alone stands when the page prints a dash.
    A pin name the paper does not print may never be on screen."""
    # a port with no true page (true_page: two pages print it) reads the pages that hold its labels
    texts = docs.search_texts(port["doc"]) or {}
    words = " ".join(str(texts.get(n, "")) for n in ([port["page"]] if port["page"] else port.get("seen_on") or [])).split()
    seen = set()
    for i in range(len(words)):
        for n in (1, 2, 3):
            seen.add(_squash(" ".join(words[i:i + n])))
    dash = any(w.strip(DASHES + "-") == "" for w in words)
    out = {}
    for n, lab in port["pins"].items():
        key = _squash(lab)
        if (key and key in seen) or (not key and str(lab).strip() and dash):
            out[n] = lab
    return out


def _page(port):
    """The page that prints this port's pin table: for a web page held as text, the page of its printed copy."""
    if port and port["doc"] in PRINTED_COPY:
        copy = print_cut(port["doc"], [(lab, norm_signal(lab) in ("CANH", "CANL")) for lab in port["pins"].values()])
        if copy:
            return copy[1]
    return port["page"] if port else None


def not_plug(name):
    """The kind of connector when the paper's port name says it is not an 8 pin
    network plug ("6pin Terminal", "screw terminal"); None for a plain name. The name only: it is the paper's word."""
    t = str(name or "").lower()
    if re.search(r"rj ?45|network|ethernet", t):
        return None
    m = re.search(r"(\d+)\s*-?\s*pins?\b\s*(terminal|plug|connector|socket)?", t)
    if m and m.group(1) != "8":
        return f"{m.group(1)} pin {m.group(2) or 'connector'}"
    for kind in ("screw terminal", "spring terminal", "terminal"):
        if re.search(rf"\b{kind}", t):
            return kind
    return None


def _can_pair(port):
    """True when a port's table gives one CAN-H pin and one CAN-L pin by our own label rule."""
    if not port:
        return False
    sig = [norm_signal(lab) for lab in (port.get("pins") or {}).values()]
    return sig.count("CANH") == 1 and sig.count("CANL") == 1


def _side(port, which, manuals):
    if not port:
        doc = (manuals or {}).get(which)
        return {"side": SIDE[which], "port": "", "doc": doc_title(doc), "page": None, "pins": {},
                **({"source": doc_title(doc), **_link(doc)} if doc else {})}
    shown = dict(_printed(port))
    # every pin our rule reads as CAN-H or CAN-L is named ("BAT CAN H": CAN-H)
    shown.update({n: lab for n, lab in (port.get("pins") or {}).items() if norm_signal(lab) in ("CANH", "CANL")})
    return {"side": SIDE[which], "port": port.get("name", ""), "doc": doc_title(port["doc"]), "page": _page(port),
            "pins": {str(n): short_label(lab) for n, lab in sorted(shown.items(), key=lambda kv: int(kv[0]))},
            "source": f"{doc_title(port['doc'])}{at(port['doc'], _page(port))}", **_link(port["doc"], _page(port))}


# A web page we hold as text, with a PDF print of the same page beside it: the cut comes from the print.
# Paths under data/raw.
PRINTED_COPY = {"victron-ve-can-bms-cable": "manuals/cable-test/victron_vecan_bms_cables_cable-page.pdf"}


def print_cut(doc, labels):
    """(served path, page) of a cut of the printed copy of a web page, the used labels boxed; None when there is no
    copy or no page of it holds every used label."""
    if doc not in PRINTED_COPY:
        return None
    import pymupdf
    path = docs.RAW / PRINTED_COPY[doc]
    if not path.exists():
        return None
    used = [t for t, u in labels if u and t and len(t) >= 3]
    key = f"{doc}-print"
    docs.FILES.setdefault(key, str(path))
    with pymupdf.open(path) as d:
        page = next((k + 1 for k, pg in enumerate(d) if used and all(pg.search_for(t) for t in used)), None)
    return (pin_cut(key, page, labels), page) if page else None


def _paper(port, which, used):
    # with no wire drawn the cut is found by the port's own CAN-H and CAN-L labels,
    # so the picture shows the pin table of that port and not some other part of the page
    port = dict(port, pins={str(n): lab for n, lab in port["pins"].items()})  # the live reply keys its pins by number
    find = used or {int(n) for n, lab in port["pins"].items() if norm_signal(lab) in ("CANH", "CANL")}
    labels = [(lab, int(n) in find) for n, lab in port["pins"].items()]
    cells = (port.get("name", ""), {str(n): port["pins"][str(n)] for n in sorted(find) if str(n) in port["pins"]})
    if cell_boxes(port["doc"], port["page"], *cells) is None:  # one column of names: the rings stay on the labels
        picture, notes = pin_cut(port["doc"], port["page"], labels), []
    else:  # columns for two or more ports: the rings stay in this port's column
        picture = pin_cut(port["doc"], port["page"], labels, cells=cells)
        notes = printed_notes(port["doc"], port["page"], *cells) if picture else []
    source = f"{doc_title(port['doc'])}{at(port['doc'], port['page'])}"
    if not picture and port["page"]:
        copy = print_cut(port["doc"], labels)
        if copy:
            picture, source = copy[0], f"{doc_title(port['doc'])}{at(port['doc'], copy[1], copy=True)}"
    ringed = (cut_info(picture) or {}).get("rings")
    if picture and ringed is not None and ringed < len(find):  # say why a used pin has no ring on the page
        notes = notes + [f"No ring on this page for pin {', '.join(str(n) for n in sorted(find))}: "
                         "we found no box for its words."]
    title = f"{SIDE[which]}: what its paper prints" if picture else f"{SIDE[which]}: typed from its page"
    return {"title": title, "picture": picture, **({"whole": True} if _whole(picture) else {}),
            **({"printed_notes": notes} if notes else {}), "source": source, "used": sorted(used),
            **_link(port["doc"], port["page"]),
            "rows": [[int(n), lab] for n, lab in sorted(_printed(port).items(), key=lambda kv: int(kv[0]))]}


def _fact_page(doc, page, text):
    """The page of doc whose text prints text (its words of 4 or more letters or with a digit, 80% of them): the
    named page when it does, else the first page that does, else None (Deye's "baud rate:
    500kbps" showed page 10, the manual prints it on page 9)."""
    import re
    words = [w.lower() for w in re.findall(r"[A-Za-z0-9]+", str(text)) if len(w) >= 4 or re.search(r"\d", w)]
    if not doc or not words:
        return page
    try:
        texts = docs.search_texts(doc) or {}
    except (KeyError, OSError):
        return page
    if not texts:
        return page

    def prints(p):
        t = " ".join(re.findall(r"[a-z0-9]+", str(texts.get(p, "")).lower()))
        return sum(w in t for w in words) >= 0.8 * len(words)
    if page in texts and prints(page):
        return page
    return next((p for p in sorted(texts) if prints(p)), None)


# A setting is shown only when its words carry the value the paper prints:
# "Closed Loop Protocol" or "DIP Switch ADD" alone tell the person nothing.
_VALUE = re.compile(r":\s*\S|=|->|\u2192|\bto\b\s+\S|\b(?:ON|OFF)\b|\bdefault\b|\bmust be\b|\bselect\b\s+\S|['\"\u201c\u201d]"
                    r"|\b(?:code|address|id|no\.?)\s*\d+|^\d+\.?\s+\w", re.I)  # "08 Lib": setting 08, value Lib
_CASE = re.compile(r"\b(?:ON|OFF)\b")


def has_value(text):
    t = str(text or "")
    m = [x for x in _VALUE.finditer(t)]
    return any(not x.group(0).strip().lower() in ("on", "off") or _CASE.search(x.group(0)) for x in m)


def _settings(cable):
    out = []
    for s in cable.get("settings") or []:
        if not has_value(s["setting"]):
            continue
        page = _fact_page(s.get("doc"), s.get("page"), s["setting"])
        item = {"setting": s["setting"], "source": f"{doc_title(s.get('doc'))}{at(s.get('doc'), page)}",
                **_link(s.get("doc"), page),
                "for_this_pair": s.get("for_this_pair", True)}
        if s.get("note"):
            item["note"] = s["note"]
        out.append(item)
    return out


def _model(pair, which):
    return pair["inverter" if which == "a" else "battery"]["model"]


def ask_line(pair, side):
    """The question for the maker of one box: a greeting, the other box by brand and model, and what the table is for."""
    other = "b" if side == "a" else "a"
    part = pair["battery" if other == "b" else "inverter"]
    mine, theirs = (f"my {_model(pair, side)}", f"a {part['brand'].strip()} {part['model'].strip()} {BOX[other]}")
    if side == "b":
        mine = f"my {_model(pair, side)} battery"
    return (f"Hello. I want to join {mine} to {theirs} with a data cable. Please send me the pin table of the BMS port "
            f"of the {_model(pair, side)}, so I can make that cable.")


def at(doc, page, copy=False):
    """The page part of a source line. A web page (held as text) has no pages of its own, so the line says that the
    link opens a web page, and which page of our printed copy shows the table."""
    if not page:
        return ""
    if copy or (doc and docs.FILES.get(doc) and docs.is_text(doc)):  # a printed copy is only made of a web page
        return f", web page (page {page} of our printed copy)"
    return f", page {page}"


# The rule: no cable is shown to anyone until one secret run passes both marks (0 wrong, at
# least 13 of 15 right). While False, a view that would draw a wire shows the two manuals' pages to read instead.
# Version 5 passed on 28 Dec 2026 (0 wrong, 13 of 15; docs/CABLE-SECRET-RESULT-5.md): switched on.
# A cable still needs a second reader on each side (_witnessed).
CABLES_SHOWN = True
SAY_CHECK = "Check these pins against the two makers' pages before the plug goes in."
# Which end is pin 1: our lower plug is drawn with its cable up, so the person is told how to hold a real one
# (ICC's help page: "first pin on the left with the clip pointed away from you"). docs/PIN-ONE.md holds each held
# manual's own plug picture; a manual that numbers its plug another way is named here and gets no such line.
SAY_PIN_ONE = "Pin 1: hold each plug with its clip away from you and its cable down. Pin 1 is on the left."
PIN_ONE_OTHER_WAY = set()
# "unsure" talks about the pins, not about our machine
SAY_UNSURE = "We are not sure about these pins. Read this table yourself:"
SAY_NO_SECOND = SAY_UNSURE
# Where the cable goes in, when the paper of the pins is not the box the person typed. "says" is the text
# of that page; a test reads it there.
GOES_INTO = {"victron-ve-can-bms-cable": {"page": 1, "says": "to connect a CAN-bus enabled battery to a GX device",
                                          "text": "This cable goes into the Victron GX device (its VE.Can or BMS-Can port), "
                                                  "not into the {model} itself."}}
CAN_WORDS = (("CAN-H", "CAN_H", "CANH", "CAN H", "CAN High"), ("CAN-L", "CAN_L", "CANL", "CAN L", "CAN Low"))
HELD_TEXT = "We do not show cables yet. Our cable reader is still in its test. The two manuals print their pins here:"
WIRED = ("map", "choose_port", "choose_paper")


def _pages_of(cable):
    out = []
    for s in ("a", "b"):
        port = cable.get(f"{s}_port")
        ports = port and [port] or (((cable.get("ports") or {}).get(s)) or [])
        for p in ports[:1]:
            # no picture: a cut with no label gives the whole page, too small to read (seen 28 Dec 2026)
            out.append({"side": SIDE.get(s, s), "doc": p["doc"], "page": p["page"],
                        "source": f"{doc_title(p['doc'])}{at(p['doc'], p['page'])}", **_link(p["doc"], p["page"])})
    return out


def hold(view, cable=None):
    """The view as the page may see it now. A view with a wire becomes "held": no pin, no wire, only the pages."""
    if CABLES_SHOWN or view.get("kind") not in WIRED:
        return view
    return {"kind": "held", "text": HELD_TEXT, "heading": "The cable from the two manuals", "pages": _pages_of(cable or {})}


def held_answer(answer):
    """The whole answer with the raw cable taken out when its view is held, so no pin reaches the page."""
    if CABLES_SHOWN or (answer.get("cable_view") or {}).get("kind") != "held":
        return answer
    out = dict(answer)
    out["cable"] = {"wires_answer": "held", "calls": (answer.get("cable") or {}).get("calls") or []}
    return out


def cable_view(cable, pair):
    return hold(_cable_view(cable, pair), cable)


BRAND_SHOWN = {"victron": "Victron Energy", "solark": "Sol-Ark", "felicity": "Felicity Solar", "uz": "UZ Energy",
               "sma": "SMA", "byd": "BYD", "homegrid": "HomeGrid", "weco": "WeCo"}


def _held(cable, pair):
    """No dead end: the brands and models we hold for each side with no manual, each a tap that fills the box. Reads
    engine.cable.COVERS, the same list the reader looks in. Both sides lack: {"side": "both", "sides": [one, other]}."""
    lack = [s for s, k in (("inverter", "a"), ("battery", "b")) if not (cable.get("manuals") or {}).get(k)]
    if not lack:
        return None
    if len(lack) == 2:
        sides = [_held_side(s) for s in lack]
        return {"side": "both", "sides": sides, "models": sides[0]["models"] + sides[1]["models"]}
    return _held_side(lack[0])


def _held_side(side):
    from engine.cable import COVERS
    from engine.names import compact
    models = []
    for doc, (kind, maker, names) in COVERS.items():
        if kind != side or doc in LEAVE_OUT_OF_HELD:
            continue
        brand = BRAND_SHOWN.get(maker, maker.title() if maker.isalpha() else maker)
        for m in names:
            if not any(x["brand"] == brand and compact(x["model"]) == compact(m) for x in models):  # SE-G5.1Pro-B: once
                models.append({"brand": brand, "model": m})
    return {"side": side, "models": sorted(models, key=lambda x: (x["brand"].lower(), x["model"]))}


LEAVE_OUT_OF_HELD = {"victron-gx-manual"}  # a GX device is not an inverter one types; the MultiPlus row leads to it


def _maybe(pair):
    """Held models close to a typed one, for a brand we hold (walk of 28 Dec 2026: "Discover HELOIS" ended in "We
    hold no manual"). The person taps one; the app never swaps a model by itself. Reads engine.cable.COVERS only."""
    import difflib
    from engine.cable import COVERS
    from engine.names import compact
    out = []
    for side, kind in (("inverter", "inverter"), ("battery", "battery")):
        brand, model = (pair or {}).get(side, {}).get("brand", ""), (pair or {}).get(side, {}).get("model", "")
        held = [(maker, m) for k, maker, models in COVERS.values() if k == kind and compact(brand) and
                (maker.startswith(compact(brand)) or compact(brand).startswith(maker)) for m in models]
        if not held or compact(model) in {compact(m) for _, m in held}:
            continue
        by = {compact(m): (maker, m) for maker, m in held}
        digits = re.sub(r"\D", "", compact(model))  # other digits are another model (US5000 is not US3000C)
        for c in difflib.get_close_matches(compact(model), list(by), n=2, cutoff=0.75):
            if re.sub(r"\D", "", c) == digits:  # the held brand's own name, never the typed one (our own test walk typed "Dey" for Deye)
                out.append({"side": side, "brand": BRAND_SHOWN.get(by[c][0], by[c][0].title() if by[c][0].isalpha() else by[c][0]), "model": by[c][1]})
    return out


def _witnessed(cable):
    """True when every side the answer would let a person wire has a second reader's mark (engine.witness.check
    writes cable["witness"] only when each side agreed)."""
    from engine.witness import _items
    try:
        sides = {s for s, *_ in _items(cable)}
    except (KeyError, TypeError):
        return False
    return bool(sides) and sides <= set(cable.get("witness") or {})


def _not_witnessed(cable):
    """The unsure view for an answer with no second reader on some side: the page of that side, no pin, no wire."""
    seen = set(cable.get("witness") or {})
    ports = [(s, cable.get(f"{s}_port")) for s in ("a", "b")]
    ports += [(s, p) for s, ps in (cable.get("ports") or {}).items() for p in ps]
    side, port = next(((s, p) for s, p in ports if p and s not in seen), next((sp for sp in ports if sp[1]), ("a", None)))
    port = port or {"doc": (cable.get("manuals") or {}).get(side), "page": None}
    return _unsure_view(side, port["doc"], port["page"])


def _can_labels(doc, page):
    """The CAN-H and CAN-L words as this page prints them (the first spelling found of each), to cut its table."""
    if not doc or not page or not docs.FILES.get(doc) or docs.is_text(doc) or not docs.doc_path(doc).is_file():
        return []
    import pymupdf
    with pymupdf.open(docs.doc_path(doc)) as d:
        pg = d[page - 1]
        return [(w, True) for words in CAN_WORDS for w in [next((w for w in words if pg.search_for(w)), None)] if w]


PICTURE_HOWS = ("ocr", "silent_proof", "runaway")  # a reading of the page's pictures found the pins, or the reader ran out


def _has_page(doc):
    """True when this PC or host holds the paper as a PDF whose pages it can search for words."""
    return bool(doc) and bool(docs.FILES.get(doc)) and not docs.is_text(doc) and docs.doc_path(doc).is_file()


def _no_port_table(side, pair):
    """No right table known: say so, show no page, and give the line to ask the maker."""
    box = BOX[side]
    return {"kind": "no_port_table", "side": side,
            "heading": f"We did not find the battery port's table in the {box}'s manual",
            "text": "We draw no cable, and we show no table: the tables we found are for other ports. Ask the maker.",
            "ask_maker": {"title": f"Ask the maker of the {box}",
                          "line": ask_line(pair, side)}}


def _unsure_view(side, doc, page):
    """Unsure: plain words, a cut of the pin table, and the whole page one tap away (points 5 and 6)."""
    whole = pin_cut(doc, page, [])
    cut = pin_cut(doc, page, _can_labels(doc, page)) or whole
    v = {"kind": "unsure", "text": SAY_UNSURE, "side": side, "doc": doc, "page": page,
         "source": f"{doc_title(doc)}{at(doc, page)}", **_link(doc, page),
         "picture": cut, "page_picture": whole}
    info = cut_info(cut) if cut != whole else None
    if info:
        v["picture_letter_pt"], v["picture_width_pt"] = info["letter_pt"], info["width_pt"]
    return v


def _table_rows(port):
    """{pin: what the row prints} for every row of the page's pin table that holds the port's pins, read by code from
    the page's words.
    The table is a column of lone pin numbers in a row (1, 2, 3 ...); each number's row words right of it, up to the
    first wide gap, are what it prints. {} when the page has no such column, or when its rows do not print the
    port's own CAN-H and CAN-L at their pins (then the reply's pins stand alone)."""
    from engine import witness
    from engine.schema import norm_signal
    pins = {int(n): lab for n, lab in (port.get("pins") or {}).items()}
    if not pins or not port.get("doc") or not port.get("page"):
        return {}
    try:
        words = witness.page_words(port["doc"], port["page"])
    except Exception:  # noqa: BLE001  a page the host or this PC cannot read gives the reply's pins only
        return {}
    nums = [(int(w[4]), w) for w in words if re.fullmatch(r"[1-9]|1[0-6]", str(w[4]))]

    def mid(w):
        return (w[1] + w[3]) / 2
    for n0, w0 in nums:
        if n0 != min(pins):
            continue
        col = sorted([(n, w) for n, w in nums if abs(w[0] - w0[0]) < 6], key=lambda nw: mid(nw[1]))
        k = next(i for i, (n, w) in enumerate(col) if w is w0)
        lo = hi = k
        while lo > 0 and col[lo - 1][0] == col[lo][0] - 1:
            lo -= 1
        while hi + 1 < len(col) and col[hi + 1][0] == col[hi][0] + 1:
            hi += 1
        run = col[lo:hi + 1]
        if not set(pins) <= {n for n, _ in run} or len(run) < 3:
            continue
        rows = {}
        for n, w in run:
            h = max(w[3] - w[1], 1)
            right = sorted((x for x in words if x is not w and abs(mid(x) - mid(w)) < 0.6 * h and x[0] > w[2] + 2),
                           key=lambda x: x[0])
            cell = []
            for x in right:
                if cell and x[0] - cell[-1][2] > 12:
                    break
                cell.append(x)
            if cell:
                rows[n] = " ".join(str(x[4]) for x in cell)
        same = all(norm_signal(rows.get(n, "")) == norm_signal(lab) for n, lab in pins.items()
                   if norm_signal(lab) in ("CANH", "CANL"))
        if same and rows:
            return rows
    return {}


def _leave_empty(port, which, used):
    """Every printed pin of the port that carries no wire, grouped by the name the paper prints:
    "Inverter pins 1, 2, 4, 5: the paper prints NC. Pin 3: NET-C (V-). Pin 6: NET-S (V+)." The pins come from the
    reply and from the page's own pin table (_table_rows)."""
    groups = {}
    printed = {int(n): lab for n, lab in _printed(port).items()}
    for n, lab in _table_rows(port).items():
        printed.setdefault(n, lab)
    for n, lab in sorted(printed.items()):
        if int(n) not in used:
            groups.setdefault(str(lab).strip(), []).append(int(n))
    if not groups:
        return None
    parts = []
    for k, (lab, pins) in enumerate(groups.items()):
        word = ("pins " if len(pins) > 1 else "pin ") + ", ".join(map(str, pins))
        parts.append(f"{SIDE[which]} {word}: the paper prints {lab}." if k == 0 else f"{word[0].upper()}{word[1:]}: {lab}.")
    if any("GND" in norm_signal(lab) for lab in groups):  # the reason is our own rule (engine/schema.py)
        parts.append(SAY_GROUND)
    return {"side": SIDE[which], "pins": [n for ps in groups.values() for n in ps], "why": " ".join(parts),
            "page": _page(port)}


SAY_GROUND = "We draw a ground wire only when both papers name a CAN ground."


PORT_WORDS = {"port", "interface", "connector", "socket"}
SAY_TWO_LAYOUTS = "We draw no cable. Ask the maker which one is right."


def same_port_name(x, y):
    """Two printed port names that a person cannot tell apart on the box: equal after lower case, without a
    "(CAN-H pin ...)" tail, punctuation and the words port, interface, connector, socket.
    "VE.Can" = "VE.Can port"; "INV COM Port" and "Inverter Communication
    Port" stay two ports."""
    def key(name):
        t = re.sub(r"\(\s*can[^)]*\)?\s*$", "", str(name).lower())
        t = re.sub(r"[^\w\s]", "", t)
        return "".join(w for w in t.split() if w not in PORT_WORDS)
    return bool(key(x)) and key(x) == key(y)


def _two_layouts(ports):
    """The options of a port choice that carry one printed name with other CAN pins, or [] when there are none."""
    for i, p in enumerate(ports):
        for q in ports[i + 1:]:
            if same_port_name(p["name"], q["name"]) and (p["can_h"], p["can_l"]) != (q["can_h"], q["can_l"]):
                return [p, q]
    return []


def _choice_cuts(cable, side, ports):
    """One cut for each page of the given options, with the CAN labels the reader found there."""
    papers = []
    for doc, page in dict.fromkeys((p["doc"], p["page"]) for p in ports):
        labels = [(lab, True) for p in (cable.get("ports") or {}).get(side, []) if (p["doc"], p["page"]) == (doc, page)
                  for n, lab in p["pins"].items() if norm_signal(lab) in ("CANH", "CANL")]
        pic = pin_cut(doc, page, labels, every_hit=True)
        papers.append({"picture": pic, **({"whole": True} if _whole(pic) else {}), "source": f"{doc_title(doc)}{at(doc, page)}",
                       **_link(doc, page)})
    return papers


def _whole(picture):
    """True when the cut is the whole page (no table found): the page shows it at full width, a tap opens it."""
    return bool(picture) and bool((cut_info(picture) or {}).get("whole"))


def _cable_view(cable, pair):
    kind = cable.get("wires_answer")
    if kind == "choose_port" or (kind == "map" and cable.get("wires")):
        if not _witnessed(cable):  # no second reader, no cable
            return _not_witnessed(cable)
    if kind == "not_drawn":
        return {"kind": "not_drawn", "text": cable.get("reason", "")}
    manuals = cable.get("manuals") or {}
    if kind == "papers_silent" and str(cable.get("reason", "")).startswith("We hold no manual"):
        v = {"kind": "no_manual", "text": cable["reason"],
             "lack": [BOX[s] for s in ("a", "b") if not manuals.get(s)]}  # the page offers the file box for these
        maybe = _maybe(pair)
        if maybe:
            v["maybe"] = maybe
        held = _held(cable, pair)
        if held:
            v["held"] = held
        return v
    if kind == "unsure":  # no wire without a second witness; the person reads the paper
        u = cable["unsure"]
        # never a port our own rule refused for the battery, and never a
        # page that prints no CAN label: the person would read the wrong table (J01: a crossed cable)
        # a page whose pins are a picture is judged by the reading of that picture, not by its text (F10, F12, F13, G14)
        if u.get("how") == "wrong_port" or (u.get("how") not in PICTURE_HOWS and _has_page(u["doc"])
                                            and not _can_labels(u["doc"], u["page"])):
            return _no_port_table(u["side"], pair)
        # "Read it here" names the true page, or no page; the kind of view never changes, and a
        # page whose pins a picture reading found stays
        if u.get("how") not in PICTURE_HOWS:
            same = [p for p in (cable.get(f"{u.get('side')}_port"),) if p and p.get("doc") == u.get("doc")]
            page, _ = true_page(u.get("doc"), u.get("page"), list(same[0]["pins"].values()) if same else [])
            u = dict(u, page=page)
        return _unsure_view(u["side"], u["doc"], u["page"])
    if kind == "choose_port":
        side = cable["port_choice"]["side"]
        twin = _two_layouts(cable["port_choice"]["ports"])
        if twin:  # one port, two layouts: the person cannot pick by the box, so no button and no wire (counts as unsure)
            return {"kind": "two_layouts", "side": side, "heading": "This manual prints two layouts for one port",
                    "cuts": _choice_cuts(cable, side, twin), "text": SAY_TWO_LAYOUTS}
        options = []
        for p in cable["port_choice"]["ports"]:
            options.append({"name": p["name"], "page": p["page"],
                            "label": f"{p['name']}, page {p['page']}" + ("" if "(CAN-H pin" in p["name"] else
                                                                       f": CAN-H pin {p['can_h']}, CAN-L pin {p['can_l']}")
                                     + (f" ({not_plug(p['name'])}, not a network plug)" if not_plug(p["name"]) else ""),
                            "view": _cable_view(wires_for_port(cable, p["name"]), pair)})
        many = {2: "two", 3: "three", 4: "four", 5: "five"}.get(len(cable["port_choice"]["ports"]), "more than one")
        head = f"The {BOX[side]}'s manual prints {many} ports"  # the side the question asks about
        papers = _choice_cuts(cable, side, cable["port_choice"]["ports"])  # point 5: the cut stands above the buttons
        return {"kind": "choose_port", "heading": head, "options": options, "cuts": papers,
                "question": f"Which port does your {BOX[side]} have? Look for the printed name on the {BOX[side]}."}
    if kind == "choose_paper":
        ch = cable["paper_choice"]
        outs = cable.get("paper_outs") or {}
        options = [{"doc": p["doc"], "label": f"{doc_title(p['doc'])}, {p['date']}: CAN-H pin {p['can_h']}, CAN-L pin {p['can_l']}",
                    "view": _cable_view(outs[p["doc"]], pair) if p["doc"] in outs else None} for p in ch["papers"]]
        return {"kind": "choose_paper", "heading": f"Two manuals for this {BOX[ch['side']]} print other pins",
                "question": ch["say"], "options": options}
    a, b = cable.get("a_port"), cable.get("b_port")
    wires = [{"signal": SIGNAL_WORDS.get(norm_signal(w.get("signal")), w.get("signal")), "a": w["a_pin"], "b": w["b_pin"]}
             for w in cable.get("wires") or []] if kind == "map" else []
    used = {"a": {int(w["a"]) for w in wires}, "b": {int(w["b"]) for w in wires}}  # a picked port gives text pins ("4")
    if not wires:  # with a wire the second check has already found the page
        a, b = _true_port(a), _true_port(b)
    v = {"kind": "map" if wires else "silent",
         "heading": "The cable from the two manuals" if wires else "What the two manuals print",
         "a": _side(a, "a", manuals), "b": _side(b, "b", manuals), "wires": wires,
         "papers": [_paper(p, s, used[s]) for p, s in ((a, "a"), (b, "b")) if p],
         "leave_empty": [], "settings": _settings(cable), "notes": cable.get("notes", "")}
    if wires and a and a["doc"] in GOES_INTO:
        g = GOES_INTO[a["doc"]]
        v["goes_into"] = {"text": g["text"].format(model=_model(pair, "a")),
                          "source": f"{doc_title(a['doc'])}{at(a['doc'], g['page'])}", **_link(a["doc"])}
    odd = [(s, not_plug(p["name"])) for p, s in ((a, "a"), (b, "b")) if p and not_plug(p.get("name"))]
    if wires and odd:  # never drawn as an 8 pin plug: the person reads the paper's table
        v["not_plug"] = [{"side": s, "say": f"The {BOX[s]}'s port is a {k}, not a network plug. "
                                            "Join the pins as its table shows."} for s, k in odd]
    if wires and not v.get("not_plug") and not {p["doc"] for p in (a, b) if p} & PIN_ONE_OTHER_WAY:
        v["pin_one"] = SAY_PIN_ONE
    if wires:
        v["check"] = SAY_CHECK  # point 3: the person checks the pins against the makers' pages
        if v.get("not_plug"):  # a terminal has no plug
            v["check"] = SAY_CHECK.replace("before the plug goes in", "before you join the wires")
    for p, s in ((a, "a"), (b, "b")):  # by code from the pin table, never the AI's words
        if wires and p:
            item = _leave_empty(p, s, used[s])
            if item:
                v["leave_empty"].append(item)
    seen = False  # the ground rule is said once, on the first line that leaves a ground empty
    for item in v["leave_empty"]:
        if SAY_GROUND in item["why"]:
            if seen:
                item["why"] = item["why"].replace(" " + SAY_GROUND, "")
            seen = True
    for lo in cable.get("left_out") or []:  # the code's own reason (engine/schema.py), with its side and pin in front
        why = lo.get("why", "")
        said = {n for x in v["leave_empty"] if x.get("side") == "Inverter" for n in x.get("pins") or []}
        if lo.get("a_pin") and int(lo["a_pin"]) in said:
            continue  # one fact, one time: the pin's line above already says to leave it empty
        if "name a CAN ground" in why:  # the ground rule is said once on a screen
            if not lo.get("a_pin"):
                if seen:
                    continue
                why = SAY_GROUND
            else:
                why = re.sub(r";? ?a ground wire is drawn only when both papers name a CAN ground, so it is left out", "",
                             why) + (". " + SAY_GROUND if not seen else ", so it is left out.")
            seen = True
        v["leave_empty"].append({"side": "Inverter" if lo.get("a_pin") else "", "pins": [lo["a_pin"]] if lo.get("a_pin") else [],
                                 "why": f"Inverter pin {lo['a_pin']}: {why}" if lo.get("a_pin") else why,
                                 "page": _page(a)})
    missing = [s for s, p in (("a", a), ("b", b)) if not p]
    if wires:
        v["summary"] = "Both manuals print their pins. The cable comes from them."
    elif len(missing) == 1:
        other = BOX["b" if missing[0] == "a" else "a"]
        v["summary"] = (f"The {other}'s manual prints its pins. The {BOX[missing[0]]}'s manual we hold prints no pins "
                        "for its port, so we draw no wire.")
    elif missing:
        v["summary"] = "Neither manual we hold prints a pin table for this port, so we draw no wire."
    else:
        # reader 6 (set 5, J05, J10): no CAN-H and CAN-L pin we read in a table is said so. when both
        # tables hold them a cable can always be made, so the true reason is that our own check stopped it
        no_can = [s for s, p in (("a", a), ("b", b)) if not _can_pair(p)]
        if no_can:
            who = "Neither manual" if len(no_can) == 2 else f"The {BOX[no_can[0]]}'s manual"
            v["summary"] = (f"{who} prints a pin table, but we found no CAN-H and CAN-L pins in it, so we draw no wire."
                            if len(no_can) == 1 else
                            "Both manuals print a pin table, but we found no CAN-H and CAN-L pins in them, so we draw no wire.")
            v["no_can"] = no_can
        else:
            v["summary"] = "Both manuals print CAN pins, but our check could not confirm them, so we draw no wire."
    if wires:
        v["caption"] = ", ".join(f"{w['signal']}: pin {w['a']} to pin {w['b']}" for w in wires) + ". Empty slots stay empty."
    else:
        missing = [s for s, p in (("a", a), ("b", b)) if not p]
        v["caption"] = (f"No wire: the {BOX[missing[0]]}'s pins are not printed." if missing
                        else "No wire: we found no CAN-H and CAN-L pins to join." if v.get("no_can")
                        else "No wire: our check could not confirm the pins.")
        if len(missing) == 1:
            s = missing[0]
            v["noport"] = f"The {BOX[s]}'s manual we hold prints no pin table for this port."
            v["ask_maker"] = {"title": f"Ask the maker of the {BOX[s]}",
                              "line": ask_line(pair, s)}
    return v
