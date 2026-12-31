"""The second witness.

A pin may carry a wire only when a second reading gives the same pin for the same label:
- the text witness (no AI): the page's own text layer has the label and the pin number in one row or one column of the
  same table, found by the position of the words;
- the picture witness (one short AI call for each picture): the page's pictures are cut out large, and the model only
  copies the cells. Code joins pin number and label by row or column, never the model.
Both agree on CAN-H and CAN-L: the wire may be drawn. They differ, or there is no witness: no wire ("unsure").
Rows C5 and C6 of the first cable test moved every label one cell; this is the net for that.
"""
import io
import json
import re

from engine import docs
from engine.ask import VISION_MODEL
from engine.schema import parse_json
from engine.schema import norm_signal

PICTURE_QUESTION = ("Copy the cells exactly as printed, row by row, from left to right. An empty cell is an empty text. "
                    "Copy every table in the picture. Give only JSON: {\"rows\": [[\"cell\", \"cell\"], ...]}. "
                    "If the picture holds no table, give {\"rows\": []}.")
MIN_WIDTH = 1600
MAX_DPI = 400
MAX_PICTURES = 6
SIGNALS = ("CANH", "CANL")
PIN = re.compile(r"(?:pin\s*)?0?([1-8])", re.I)

SAY_DIFFER = "This paper prints its pins as a picture, and our two readings differ. Read it here:"
SAY_TEXT_DIFFER = "This paper's own text gives other pins than our reading. Read it here:"
SAY_NONE = "We found no second reading of this paper's pins. Read it here:"


def _empty():
    return {s: set() for s in SIGNALS}


def _pin(text):
    m = PIN.fullmatch(text.strip().strip("()[].:,;"))
    return int(m.group(1)) if m else None


def _labels(words):
    """Every CAN-H or CAN-L label on the page as (signal, x0, y0, x1, y1). A label may be one word or up to three
    neighbouring words on one line ("CAN Hi", "BAT CAN H")."""
    lines = {}
    for w in words:
        lines.setdefault((w[5], w[6]), []).append(w)
    found = []
    for ws in lines.values():
        ws = sorted(ws, key=lambda w: w[0])
        for i in range(len(ws)):
            for n in (1, 2, 3):
                part = ws[i:i + n]
                if len(part) < n or any(b[0] - a[2] > 8 for a, b in zip(part, part[1:])):
                    break
                sig = norm_signal(" ".join(w[4] for w in part))
                if sig in SIGNALS:
                    found.append((sig, part[0][0], min(w[1] for w in part), part[-1][2], max(w[3] for w in part)))
                    break
    return found


LOOKALIKE = {"S": "5", "s": "5", "O": "0", "o": "0", "I": "1", "l": "1", "|": "1", "Z": "2", "B": "8", "G": "6"}


def pin_column_digits(words):
    """The second reading only: one letter that looks like a digit ("S" for 5) and stands in a column of at least two
    pin numbers is read as that digit. Elsewhere a letter stays a letter."""
    words = list(words or [])
    out = []
    for i, wd in enumerate(words):
        t = wd[4].strip()
        if t in LOOKALIKE:
            col = [v for j, v in enumerate(words) if j != i and _pin(v[4]) is not None
                   and v[0] <= wd[2] + 2 and v[2] >= wd[0] - 2 and abs(v[1] - wd[1]) > 2]
            if len({_pin(v[4]) for v in col}) >= 2:
                wd = (wd[0], wd[1], wd[2], wd[3], LOOKALIKE[t]) + tuple(wd[5:])
        out.append(wd)
    return out


DASHES = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\u00ad"
_SIG = r"((?:bms|bat|inv)?[\s_-]*can[\s_-]*\d?[\s_-]*(?:high|low|hi|lo|h|l))(?![a-z])"
_SEP = r"\s*[:=-]+(?:\s*[:=-]+)*\s*"  # a label and its pin are joined by a mark, never by a space only
INLINE = [re.compile(_SIG + _SEP + r"pin\s*0?([1-8])(?!\d)", re.I),  # CANH---pin1, CAN-H: pin 4
          re.compile(r"(?<![a-z0-9])pin\s*0?([1-8])(?!\d)" + _SEP + _SIG, re.I),  # Pin 4: CAN-H, pin7=CANH
          re.compile(r"(?<![a-z0-9.])0?([1-8])\s*=\s*" + _SIG, re.I)]  # 4 = CAN_H


def _rows_by_place(words):
    """Words in rows by their height on the page, left to right. The free reader gives each piece of a line its own
    line number (Sofar p16: "CAN port", "CANH---pin1" and "CANL-" are three lines), so its numbers are not used."""
    out = []
    for wd in sorted(words, key=lambda x: (x[1] + x[3]) / 2):
        cy, hgt = (wd[1] + wd[3]) / 2, max(wd[3] - wd[1], 1)
        if out and abs(cy - out[-1][0]) < 0.6 * max(hgt, out[-1][1]):
            out[-1][2].append(wd)
        else:
            out.append([cy, hgt, [wd]])
    return [sorted(r[2], key=lambda x: x[0]) for r in out]


def _squash(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def inline_read(words, port_name=None):
    """Version 5 (rows G03, G04): pins written in words, not in a table ("CANH---pin1", "Pin 4: CAN-H", "4 = CAN_H").
    Each line of the page is read as one text, every kind of hyphen made the same. A pair is a CAN-H and a CAN-L on
    one line, or on the next line when a line holds only one of them. {"CANH", "CANL", "pairs"}."""
    rows, leads = [], []
    for ws in _rows_by_place(words):
        text = " ".join(x[4] for x in sorted(ws, key=lambda x: x[0]))
        for d in DASHES:
            text = text.replace(d, "-")
        hits = []
        for k, rx in enumerate(INLINE):
            for m in rx.finditer(text):
                sig, pin = (m.group(1), m.group(2)) if k == 0 else (m.group(2), m.group(1))
                if norm_signal(sig) in SIGNALS:
                    hits.append((m.start(), norm_signal(sig), int(pin)))
        hits = sorted(set(hits))
        rows.append(hits)
        leads.append(_squash(text[:hits[0][0]]) if hits else "")
    out = _empty()
    out["pairs"] = set()
    named = {}
    for i, hits in enumerate(rows):
        for _, sig, pin in hits:
            out[sig].add(pin)
        hs = [p for _, sg, p in hits if sg == "CANH"]
        ls = [p for _, sg, p in hits if sg == "CANL"]
        if not ls and hs and i + 1 < len(rows) and not [1 for _, sg, _ in rows[i + 1] if sg == "CANH"]:
            ls = [p for _, sg, p in rows[i + 1] if sg == "CANL"]
        for j, h in enumerate(hs):  # each CAN-H with the CAN-L that follows it on its line
            if ls:
                out["pairs"].add((h, ls[min(j, len(ls) - 1)]))
                named.setdefault(leads[i], set()).add((h, ls[min(j, len(ls) - 1)]))
    if len(out["pairs"]) > 1 and port_name:
        # Two ports written in words on one page (Sofar HYD-ES p16: the inverter's CAN port 1, 2, the battery end 4, 5).
        # Only the pair whose line starts with the port's name counts; no such line, no pair (the second AI decides).
        mine = set(named.get(_squash(port_name), set()))
        out["pairs"] = mine if len(mine) == 1 else set()  # one name, two pairs (Sofar p16): the words cannot tell
    return out


def text_pins(words, port_name=None):
    """{"CANH": {pins}, "CANL": {pins}} from the words of a page (pymupdf get_text("words") tuples). For each label the
    pin number in the same row or the same column of the table is its pin."""
    found = text_read(words, port_name)[0]
    return {s: found[s] for s in SIGNALS}


def text_read(words, port_name=None):
    """(found, table): table is True when every pin found sits in a list of pin numbers (a real pin table), False when
    a pin comes from a sentence ("pin 7 = CAN-H")."""
    nums = [(n, w) for w in words if (n := _pin(w[4])) is not None]

    def cx(w):
        return (w[0] + w[2]) / 2

    def cy(w):
        return (w[1] + w[3]) / 2

    def same_row(a, b):
        return abs(cy(a) - cy(b)) < 0.6 * max(a[3] - a[1], b[3] - b[1], 1)

    def same_col(a, b):
        return a[0] <= b[2] + 2 and a[2] >= b[0] - 2

    out, in_list, placed = _empty(), [], []
    for sig, x0, y0, x1, y1 in _labels(words):
        lab = (x0, y0, x1, y1)
        best = None
        for n, w in nums:
            right_before = same_row(w, lab) and -4 <= lab[0] - w[2] < 12
            if same_row(w, lab) and (right_before or not same_col(w, lab)):  # the pin number in the label's row
                d, line = abs(cx(w) - cx(lab)), len({m for m, v in nums if v is not w and m != n and same_col(v, w)})
            elif same_col(w, lab) and not same_row(w, lab):  # the pin number in the label's column
                d, line = abs(cy(w) - cy(lab)), len({m for m, v in nums if v is not w and m != n and same_row(v, w)})
            else:
                continue
            # "Pin 5: CAN-L": the number just before the label, in its row, is its pin. Else a number in a line of
            # other DIFFERENT pin numbers is a pin list; a stray number, or "1 2 1 2" on a switch picture, is not.
            score = (right_before, min(line, 2), -d)
            if best is None or score > best[0]:
                best = (score, n)
        if best:
            out[sig].add(best[1])
            in_list.append(best[0][1] >= 2)
            placed.append((sig, lab, best[1]))
    out["pairs"] = _pairs(placed)
    inline = inline_read(words, port_name)
    if inline["pairs"]:
        for sig in SIGNALS:
            out[sig] |= inline[sig]
        out["pairs"] |= inline["pairs"]
        in_list.append(False)  # pins in a sentence: a pin table on another page ranks first
    return out, bool(in_list) and all(in_list)


def _pairs(placed):
    """(CAN-H pin, CAN-L pin) of one table: the two labels stand in neighbour rows or neighbour columns, and each CAN-H
    takes its nearest CAN-L. A page with two ports (1, 2 and 4, 5) never gives the mix 1, 5."""
    out = set()
    for sig, a, pin in placed:
        if sig != "CANH":
            continue
        ah = max(a[3] - a[1], 1)
        best = None
        for sig2, b, pin2 in placed:
            if sig2 != "CANL":
                continue
            dy = abs((a[1] + a[3]) / 2 - (b[1] + b[3]) / 2)
            row = dy < 0.6 * ah and (max(b[0] - a[2], a[0] - b[2]) < 80)
            col = a[0] <= b[2] + 2 and a[2] >= b[0] - 2 and dy < 3.5 * ah
            if row or col:
                d = dy + abs((a[0] + a[2]) / 2 - (b[0] + b[2]) / 2)
                if best is None or d < best[0]:
                    best = (d, pin2)
        if best:
            out.add((pin, best[1]))
    return out


def _table_pairs(one):
    """Pairs in one picture's table: each CAN-H pin with the nearest CAN-L pin number."""
    return {(h, min(one["CANL"], key=lambda l: (abs(l - h), l))) for h in one["CANH"]} if one["CANL"] else set()


def agree(found, h, l):
    if found.get("pairs") is not None:  # words by place: the pair must come from one table
        if not found["pairs"]:
            return "none"
        return "same" if (int(h), int(l)) in found["pairs"] else "differ"
    if not found["CANH"] or not found["CANL"]:
        return "none"
    return "same" if int(h) in found["CANH"] and int(l) in found["CANL"] else "differ"


def join_cells(rows):
    """Cells copied from a picture, joined to pins by code: a row of pin numbers labels its columns, or a column of pin
    numbers labels its rows."""
    out = _empty()
    rows = [[str(c) for c in r] for r in rows if isinstance(r, list)]
    for r_i, row in enumerate(rows):  # a row of pin numbers: the cells under (or over) each number are its labels
        pins = {j: _pin(c) for j, c in enumerate(row)}
        if sum(p is not None for p in pins.values()) >= 2:
            for other in rows[:r_i] + rows[r_i + 1:]:
                for j, cell in enumerate(other):
                    if pins.get(j) is not None and norm_signal(cell) in SIGNALS:
                        out[norm_signal(cell)].add(pins[j])
    width = max((len(r) for r in rows), default=0)
    for j in range(width):  # a column of pin numbers: the other cells of each row are its labels
        col = [_pin(r[j]) if j < len(r) else None for r in rows]
        if sum(p is not None for p in col) >= 2:
            for r, p in zip(rows, col):
                if p is None:
                    continue
                for k, cell in enumerate(r):
                    if k != j and norm_signal(cell) in SIGNALS:
                        out[norm_signal(cell)].add(p)
    return out


def page_words(doc, page):
    if docs.is_text(doc):  # a web page: each line is a row, each word sits at its place in the line
        words = []
        for li, line in enumerate(docs.page_texts(doc).get(page, "").splitlines()):
            for m in re.finditer(r"\S+", line):
                words.append((m.start() * 6.0, li * 12.0, m.end() * 6.0, li * 12.0 + 10, m.group(), li, 0, 0))
        return words
    import pymupdf
    with pymupdf.open(docs.doc_path(doc)) as d:
        return d[page - 1].get_text("words")


def _png(pix_bytes):
    from PIL import Image
    im = Image.open(io.BytesIO(pix_bytes))
    if im.width < MIN_WIDTH:
        im = im.resize((MIN_WIDTH, round(im.height * MIN_WIDTH / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "PNG")
    return buf.getvalue()


def pictures(doc, page):
    """The page's pictures cut out large (at least 1,600 px wide, up to 400 dpi), biggest first. A page that is one big
    scan, or has no pictures, is cut in three overlapping bands."""
    if docs.is_text(doc):
        return []
    import pymupdf
    with pymupdf.open(docs.doc_path(doc)) as d:
        pg = d[page - 1]
        area = pg.rect.width * pg.rect.height
        boxes = []
        for info in pg.get_image_info():
            r = pymupdf.Rect(info["bbox"]) & pg.rect
            if r.width >= 60 and r.height >= 30 and all(abs(r.x0 - b.x0) + abs(r.y0 - b.y0) > 2 for b in boxes):
                boxes.append(r)
        if not boxes or max(b.width * b.height for b in boxes) > 0.7 * area:
            h = pg.rect.height
            boxes = [pymupdf.Rect(0, y, pg.rect.width, min(h, y + h * 0.4)) for y in (0, h * 0.3, h * 0.6)]
        boxes = sorted(boxes, key=lambda b: -b.width * b.height)[:MAX_PICTURES]
        out = []
        for b in boxes:
            dpi = min(MAX_DPI, max(72, MIN_WIDTH * 72 / b.width))
            out.append(_png(pg.get_pixmap(clip=b, dpi=round(dpi)).tobytes("png")))
        return out


def look_cells(client, png):
    """One short call: the model copies the cells of one picture. (rows, cost)."""
    messages = [{"role": "user", "content": [{"type": "text", "text": PICTURE_QUESTION},
                                             {"type": "image_url", "image_url": {"url": docs.data_url(png)}}]}]
    reply = client.chat(VISION_MODEL, messages, max_tokens=2000)
    try:
        rows = (parse_json(reply["text"]) or {}).get("rows") or []
    except (ValueError, json.JSONDecodeError, AttributeError):
        rows = []
    return rows, reply["cost"]


# Version 5, part 6: a second AI reading as witness, only when our code finds nothing or differs.
# The test on Deka page 25 (28 Dec 2026, 9:27 PM, tools/second_ai_check.py, results/second-ai-deka-p25.json): the
# first reading there gave CAN-H 2, CAN-L 3; the second reading gave 1, 2, as the paper prints. It did not make the same
# mistake, so the rule lets it serve picture pages too. One page only: the practice rows are the larger test.
SECOND_AI_PICTURES = True
SECOND_QUESTION = ("This is one page of a manual. Find the pin table of the {side}'s port named \"{port}\". The page "
                   "may print a port of another device too: use only the {side}'s. Which pin number has "
                   "the label CAN-H, and which pin number has the label CAN-L? Read both numbers from the page itself. "
                   "Give only JSON: {{\"can_h\": number or null, \"can_l\": number or null}}.")
TEXT_LAYER_WORDS = 20  # a page with fewer words of its own is a picture


def page_cut_png(doc, page):
    """The page cut large around its CAN labels (text layer or free reader), or the whole page when none is found."""
    if docs.is_text(doc):
        return None
    import pymupdf
    labels = _labels(page_words(doc, page)) or _labels(docs.ocr_words(doc, page))
    with pymupdf.open(docs.doc_path(doc)) as d:
        pg = d[page - 1]
        clip = pg.rect
        if labels:
            box = pymupdf.Rect(min(x[1] for x in labels), min(x[2] for x in labels), max(x[3] for x in labels),
                               max(x[4] for x in labels))
            mx, my = docs.AGAIN_MARGIN
            clip = pymupdf.Rect(box.x0 - mx, box.y0 - my, box.x1 + mx, box.y1 + my) & pg.rect
        dpi = min(MAX_DPI, max(150, MIN_WIDTH * 72 / clip.width))
        return _png(pg.get_pixmap(clip=clip, dpi=round(dpi)).tobytes("png"))


ROLE = {"a": "inverter", "b": "battery"}


def second_ai(client, doc, page, port_name, side=None):
    """((can_h, can_l) or None, costs): one new short ask, without the first answer in it."""
    try:
        png = page_cut_png(doc, page)
    except (KeyError, IndexError, OSError, ValueError):  # a paper we cannot open gets no second reading
        png = None
    if not png or client is None:
        return None, []
    messages = [{"role": "user", "content": [
        {"type": "text", "text": SECOND_QUESTION.format(port=port_name or "the battery or BMS port",
                                                        side=ROLE.get(side, "device"))},
        {"type": "image_url", "image_url": {"url": docs.data_url(png)}}]}]
    reply = client.chat(VISION_MODEL, messages, max_tokens=2000)  # the model thinks first: 300 cut it (Deka p25)
    try:
        got = parse_json(reply["text"]) or {}
        pair = (int(got["can_h"]), int(got["can_l"]))
    except (ValueError, TypeError, KeyError, AttributeError, json.JSONDecodeError):
        pair = None
    return pair, [reply["cost"]]


def _second_ai_allowed(doc, page):
    try:
        if docs.is_text(doc):
            return False
    except KeyError:
        pass
    try:
        return bool(SECOND_AI_PICTURES) or len(page_words(doc, page)) >= TEXT_LAYER_WORDS
    except (KeyError, IndexError, OSError, ValueError):
        return False


def side_pins(client, doc, page, port_name=None):
    """(found, how, costs): the text witness first; the picture witness only when the text has no pin for a label."""
    found = text_read(page_words(doc, page), port_name)[0]
    if found["CANH"] and found["CANL"]:
        return found, "text", []
    found, costs, tables = _empty(), [], []
    for png in (pictures(doc, page) if client is not None else []):  # no client (a free check): no picture look
        rows, cost = look_cells(client, png)
        costs.append(cost)
        one = join_cells(rows)
        tables.append(one)
        for s, pins in one.items():
            found[s] |= pins
    found["tables"] = tables  # a picture witness agrees only inside one picture (two tables on a page)
    return found, ("picture" if found["CANH"] and found["CANL"] else "none"), costs


def _items(out):
    """Every (side, port, can_h, can_l) the answer would let a person wire."""
    if out.get("wires_answer") == "map":
        w = {x["signal"]: x for x in out["wires"] if x["signal"] in SIGNALS}
        return [("a", out["a_port"], w["CANH"]["a_pin"], w["CANL"]["a_pin"]),
                ("b", out["b_port"], w["CANH"]["b_pin"], w["CANL"]["b_pin"])]
    if out.get("wires_answer") == "choose_port":
        side = out["port_choice"]["side"]
        other = "b" if side == "a" else "a"
        items = [(side, p, *_pins(p)) for p in out["ports"][side]]
        if out.get(f"{other}_port") and _pins(out[f"{other}_port"]):
            items.insert(0, (other, out[f"{other}_port"], *_pins(out[f"{other}_port"])))
        return items
    return []


def _pins(port):
    h = [n for n, lab in port["pins"].items() if norm_signal(lab) == "CANH"]
    lo = [n for n, lab in port["pins"].items() if norm_signal(lab) == "CANL"]
    return (h[0], lo[0]) if len(h) == 1 and len(lo) == 1 else None


def find_page(client, doc, named, pages, h, l, cache, port_name=None, side=None):
    """(verdict, page, how, found, costs). The page the reading named is only a hint: code looks through every page we
    sent of that paper for one whose own text puts the label beside the pin, for CAN-H and CAN-L. A pin table wins over
    a sentence, then the named page, then the first page. No page confirms by text: the second look runs on the named
    page."""
    def ai():  # (verdict or None, costs): the second AI reading, at most once for each page and port
        key = ("ai", doc, named, port_name)
        fresh = key not in cache
        if fresh:
            if not _second_ai_allowed(doc, named):
                return None, []
            cache[key] = second_ai(client, doc, named, port_name, side)
        pair, costs = cache[key]
        costs = costs if fresh else []
        if pair is None:
            return None, costs
        return ("same" if pair == (int(h), int(l)) else "differ"), costs

    def read(source, pg):
        key = (source, doc, pg, port_name)
        if key not in cache:
            words = page_words(doc, pg) if source == "text" else docs.ocr_words(doc, pg)
            cache[key] = text_read(words, port_name)
        return cache[key]

    # Any word witness on the named page that finds other pins than our reading: no wire. Version 4 (row F12): when
    # the free reader differs, it reads the cut table a second time at another size; two of three readings must
    # agree (ours, the first, the second). The text layer is exact and is never outvoted.
    text_says = agree(read("text", named)[0], h, l)
    for source in ("text", "ocr"):
        found, _ = read(source, named)
        if source == "ocr" and text_says == "same":
            break  # version 5 (rows G01, G02, G12): the text layer is exact; the free reader never outvotes it
        if agree(found, h, l) == "differ":
            if source == "ocr":
                key = ("again", doc, named)
                if key not in cache:
                    cache[key] = text_read(pin_column_digits(docs.ocr_again(doc, named)))
                again = cache[key][0]
                if agree(again, h, l) == "same":
                    return "same", named, "ocr_again", again, []
                verdict, costs = ai()  # the text layer does not differ here: two AI readings against the free reader
                if verdict == "same":
                    return "same", named, "second_ai", found, costs
                return "differ", named, source, found, costs
            return "differ", named, source, found, []
    good = []
    for pg in sorted(set(pages or []) | {named}):
        for rank, source in enumerate(("text", "ocr")):
            found, table = read(source, pg)
            if agree(found, h, l) == "same":
                good.append(((table, pg == named, -rank, -pg), pg, found, source))
    if good:
        _, pg, found, source = max(good, key=lambda g: g[0])
        return "same", pg, source, found, []
    labels = [read(source, named)[0] for source in ("text", "ocr")]
    verdict, ai_costs = ai()
    if verdict:
        return verdict, named, "second_ai", labels[0], ai_costs
    if any(f["CANH"] and f["CANL"] for f in labels):  # the labels are printed in words, but not as our pair
        return "none", named, "text", labels[0], ai_costs
    key = ("look", doc, named, port_name)
    fresh = key not in cache
    if fresh:
        cache[key] = side_pins(client, doc, named, port_name)
    found, how, costs = cache[key]
    verdict = agree(found, h, l)
    if verdict == "same" and found.get("tables") is not None:
        verdict = "same" if any((int(h), int(l)) in _table_pairs(t) for t in found["tables"]) else "differ"
    return verdict, named, how, found, ai_costs + (costs if fresh else [])


def check(client, out):
    """A map or a port choice keeps its wires only when every side has a second witness that agrees."""
    import copy
    items = _items(out)
    if not items:
        return out
    out = copy.deepcopy(out)
    items = _items(out)
    out["calls"] = list(out.get("calls") or [])
    sent = out.get("pages_sent") or {}
    cache, how_by_side = {}, {}
    for side, port, h, l in items:
        named = port["page"]
        verdict, page, how, found, costs = find_page(client, port["doc"], named, sent.get(port["doc"]), h, l, cache,
                                                     port_name=port.get("name"), side=side)
        out["calls"] += costs
        how_by_side[side] = how
        if verdict != "same":
            text = SAY_NONE if verdict == "none" else (SAY_TEXT_DIFFER if how == "text" else SAY_DIFFER)
            out.update({"wires_answer": "unsure", "wires": None, "witness": how_by_side,
                        "unsure": {"side": side, "doc": port["doc"], "page": named, "port": port.get("name"),
                                   "text": text, "how": how, "ours": {"CANH": int(h), "CANL": int(l)},
                                   "second": {s: sorted(found[s]) for s in SIGNALS}}})
            out.pop("port_choice", None)
            return out
        if page != named:
            port["page_named"], port["page"] = named, page
    out["witness"] = how_by_side
    return out
