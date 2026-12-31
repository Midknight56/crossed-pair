"""A manual the person adds: "Have its manual? Add it."

The browser reads the PDF (app/own.js: pdf.js for the lines of text and the page pictures, Tesseract.js for the free
reader's words). It picks the pages with the rules of engine/pages.py and engine/cable.py and sends only those: for
each page its size in points, its lines of text, the free reader's words and one PNG at 150 dpi. The PDF never leaves
the browser.

Here the request is checked again (parse: nothing a browser sends is trusted) and made into a paper the frozen reader
can read: a stand-in for the PDF library (OwnDoc) that answers the same calls from the sent pages, under a doc id made
fresh for each answer, so two answers at once never meet. After the answer every trace goes (session): the paper
list, the page caches, the cut files. The cut of the pin table goes back inside the answer as a data URL; nothing of
the file is written down. The engine's files cable.py, witness.py, ask.py and schema.py are not changed.
"""
import base64
import binascii
import io
import json
import math
import os
import re
import shutil
import sys
import tempfile
import types
from contextlib import contextmanager
from pathlib import Path

from engine import docs

PREFIX = "own-"
TITLE = "your file"  # the answer names the source "your file, page N"
SHEET_DPI = 150      # the page pictures the browser sends; the AI pages (110 dpi) and the cuts are made from them
MAX_FILE_BYTES = 50 * 1024 * 1024  # the browser's own limits, said in one plain line each
MAX_FILE_PAGES = 600
MAX_PAGES_SENT = 16  # the most a side may send: top 8 pages, 2 next pages and the pages beside them (app/own.js)
MAX_PNG_BYTES = 6 * 1024 * 1024
MAX_PAGE_PT = 2000.0  # a page side in points (A0 is 3370 x 2384; a manual page is about 600 x 850)
MAX_LINES = 5000
MAX_WORDS = 8000
MAX_TEXT = 2000
PNG = b"\x89PNG\r\n\x1a\n"
SAY = {  # the host's own lines; the browser says the same before it sends anything
    "pages": "This file has over 600 pages. Please add the manual alone.",
    "sent": "Too many pages came from this file. Please try again.",
    "picture": "A page picture of this file is not a real PNG picture. Please try again.",
    "big": "A page picture of this file is too big. Please try again.",
    "bad": "The pages of this file did not come through whole. Please try again.",
    "none": "We found no page in this file that prints CAN pins.",
}


class Refused(ValueError):
    """The request is refused, with one plain line for the person."""


OWN = {}  # doc id -> parsed side, only while its answer runs
INFO = {}  # data URL of a cut -> what pin_cut wrote beside it (cut_info), only while its answer runs


def _num(v, low=-1.0, high=MAX_PAGE_PT + 1):
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or not low <= v <= high:
        raise Refused(SAY["bad"])
    return float(v)


def _text(v):
    if not isinstance(v, str) or len(v) > MAX_TEXT:
        raise Refused(SAY["bad"])
    return v


def _png(b64, w_pt, h_pt):
    if not isinstance(b64, str) or len(b64) > MAX_PNG_BYTES * 4 // 3 + 8:
        raise Refused(SAY["big"])
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        raise Refused(SAY["picture"]) from None
    if len(raw) > MAX_PNG_BYTES:
        raise Refused(SAY["big"])
    if not raw.startswith(PNG):
        raise Refused(SAY["picture"])
    from PIL import Image
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format != "PNG":
                raise Refused(SAY["picture"])
            size = im.size
            im.verify()
    except Refused:
        raise
    except Exception:  # noqa: BLE001  any picture PIL cannot read is not a real PNG
        raise Refused(SAY["picture"]) from None
    want = (w_pt * SHEET_DPI / 72, h_pt * SHEET_DPI / 72)
    if any(abs(got - w) > max(3.0, 0.02 * w) for got, w in zip(size, want)):
        raise Refused(SAY["picture"])  # a picture that is not of this page
    return raw


def parse(body):
    """{"a" or "b": side} from the request's "own" part, checked. Raises Refused with one plain line."""
    if not isinstance(body, dict) or not body or set(body) - {"a", "b"}:
        raise Refused(SAY["bad"])
    out = {}
    for side, data in body.items():
        if not isinstance(data, dict) or not isinstance(data.get("sent"), list):
            raise Refused(SAY["bad"])
        total = data.get("pages")
        if not isinstance(total, int) or isinstance(total, bool) or total < 1:
            raise Refused(SAY["bad"])
        if total > MAX_FILE_PAGES:
            raise Refused(SAY["pages"])
        sent = data["sent"]
        if not sent:
            raise Refused(SAY["none"])
        if len(sent) > MAX_PAGES_SENT:
            raise Refused(SAY["sent"])
        pages = {}
        for p in sent:
            if not isinstance(p, dict):
                raise Refused(SAY["bad"])
            n = p.get("n")
            if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= total or n in pages:
                raise Refused(SAY["bad"])
            w, h = _num(p.get("w"), 10), _num(p.get("h"), 10)
            lines, ocr = p.get("lines"), p.get("ocr") or []
            if not isinstance(lines, list) or len(lines) > MAX_LINES or not isinstance(ocr, list) or len(ocr) > MAX_WORDS:
                raise Refused(SAY["bad"])
            good_lines = []
            for ln in lines:
                if not isinstance(ln, list) or len(ln) != 6:
                    raise Refused(SAY["bad"])
                good_lines.append([_num(ln[0]), _num(ln[1]), _num(ln[2]), _num(ln[3]), _text(ln[4]), _num(ln[5], 0, 500)])
            good_ocr = []
            for wd in ocr:
                if not isinstance(wd, list) or len(wd) != 6 or not isinstance(wd[5], int):
                    raise Refused(SAY["bad"])
                good_ocr.append([_text(wd[0]), _num(wd[1]), _num(wd[2]), _num(wd[3]), _num(wd[4]), int(wd[5])])
            pages[n] = {"w": w, "h": h, "lines": good_lines, "ocr": good_ocr, "png": _png(p.get("png"), w, h)}
        out[side] = {"pages": total, "sent": pages}
    return out


# The words of a page, in the shape of pymupdf's get_text("words"): a line of text is cut at its spaces, and each word
# gets its share of the line's width by Helvetica's letter widths (the common type of makers' manuals; a letter not in
# the table counts 556). host/replay_pymupdf.py measures parts of words the same way.
_WIDTHS = {**{c: 667 for c in "ABEKPSVXY"}, **{c: 722 for c in "CDHNRUw"}, **{c: 778 for c in "GOQ"},
           **{c: 611 for c in "FTZ"}, "I": 278, "J": 500, "L": 556, "M": 833, "W": 944, "m": 833,
           **{c: 222 for c in "ijl"}, **{c: 278 for c in "ft ,.:;/!|"}, **{c: 333 for c in "r-()[]"},
           **{c: 500 for c in "ckvxyz"}, "_": 556}


def _width(ch):
    return _WIDTHS.get(ch, 556)


def line_words(line, li):
    """[(x0, y0, x1, y1, word, 0, line, k)] of one line [x0, y0, x1, y1, text, size]."""
    x0, y0, x1, y1, text = line[:5]
    edges, pos = [0.0], []
    for ch in text:
        edges.append(edges[-1] + _width(ch))
    k = (x1 - x0) / (edges[-1] or 1)
    out, i = [], 0
    while i < len(text):
        if text[i].isspace():
            i += 1
            continue
        j = i
        while j < len(text) and not text[j].isspace():
            j += 1
        out.append((round(x0 + edges[i] * k, 3), y0, round(x0 + edges[j] * k, 3), y1, text[i:j], 0, li, len(out)))
        i = j
    return out


def page_text(page):
    """The page's text as get_text() gives it: its lines, one under the other. app/own.js ranks the pages on it."""
    return "".join(ln[4] + "\n" for ln in page["lines"])


def squash(text):
    """The letters of a label with no space, dash, underscore, slash, dot or colon, in capitals (as
    engine/present.py _squash): "CAN H", "CAN-H" and "can_h" are one label."""
    t = str(text).upper()
    for d in "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\u00ad":
        t = t.replace(d, "-")
    return "".join(ch for ch in t if ch not in " -_/.:")


def search_words(words, needle, rect):
    """pymupdf's search_for, from the page's words: every place the text stands, case not minded, over up to 6 words
    in a row; the box holds only the matching letters (as host/replay_pymupdf.py)."""
    fold = lambda t: " ".join(str(t).lower().split())  # noqa: E731
    want = fold(needle)
    out, i = [], 0
    if not want:
        return out
    while i < len(words):
        for j in range(i, min(i + 6, len(words))):
            text = fold(" ".join(w[4] for w in words[i:j + 1]))
            at = text.find(want)
            if at < 0:
                continue
            if j > i and want in fold(" ".join(w[4] for w in words[i + 1:j + 1])):
                break
            end, pos, box = at + len(want), 0, None
            for w in words[i:j + 1]:
                t = fold(w[4])
                a, b = max(at, pos), min(end, pos + len(t))
                if a < b:
                    raw = " ".join(str(w[4]).split())
                    edge = [0.0]
                    for ch in raw:
                        edge.append(edge[-1] + _width(ch))
                    k = (w[2] - w[0]) / (edge[-1] or 1)
                    part = rect(w[0] + edge[a - pos] * k, w[1], w[0] + edge[b - pos] * k, w[3])
                    box = part if box is None else box | part
                pos += len(t) + 1
            out.append(box)
            i = j
            break
        i += 1
    return out


class _Pix:
    def __init__(self, img):
        self._img = img.convert("RGB")
        self.width, self.height = self._img.size

    @property
    def samples(self):
        return self._img.tobytes()

    def tobytes(self, fmt="png"):
        b = io.BytesIO()
        self._img.save(b, "PNG")
        return b.getvalue()

    def save(self, path):
        self._img.save(str(path), "PNG")


class OwnPage:
    def __init__(self, data, n, lib):
        self._d, self.number, self._lib = data, n - 1, lib
        self._words = None

    @property
    def rect(self):
        return self._lib.Rect(0, 0, self._d["w"], self._d["h"])

    def _all_words(self):
        if self._words is None:
            self._words = [w for li, ln in enumerate(self._d["lines"]) for w in line_words(ln, li)]
        return self._words

    def get_text(self, mode="text", *a, **k):
        if mode == "text":
            return page_text(self._d)
        if mode == "words":
            return list(self._all_words())
        if mode == "dict":
            lines = [{"bbox": tuple(ln[:4]), "spans": [{"text": ln[4], "size": ln[5], "bbox": tuple(ln[:4])}]}
                     for ln in self._d["lines"]]
            return {"width": self._d["w"], "height": self._d["h"], "blocks": [{"type": 0, "lines": lines}]}
        raise ValueError(f"get_text mode {mode!r} is not read from a person's file")

    def get_image_info(self, *a, **k):
        return []  # the second look then cuts the page in three bands (engine/witness.py pictures)

    def _ocr_words(self):
        """The free reader's words (Tesseract.js in the browser) in the shape of get_text("words")."""
        return [(w[1], w[2], w[3], w[4], w[0], 0, w[5], k) for k, w in enumerate(self._d.get("ocr") or [])]

    def search_for(self, text, *a, **k):
        """The text layer first, then the free reader's words; then the same letters with other spaces or dashes
        ("CAN H" for "CAN-H"). Only the label's own letters are boxed
        (never a box round a word that is not the label)."""
        for words in (self._all_words(), self._ocr_words()):
            hits = search_words(words, text, self._lib.Rect)
            if hits:
                return hits
        want = squash(text)
        if len(want) < 3:
            return []
        for words in (self._all_words(), self._ocr_words()):
            hits = []
            for i in range(len(words)):
                for n in (1, 2, 3):
                    run = words[i:i + n]
                    if len(run) == n and squash(" ".join(str(w[4]) for w in run)) == want:
                        box = self._lib.Rect(run[0][:4])
                        for w in run[1:]:
                            box |= self._lib.Rect(w[:4])
                        hits.append(box)
                        break
            if hits:
                return hits
        return []

    def table_box(self):
        """The pin table when no label was found: a column of pin numbers 1, 2, 3 ... (at least 4, one under the
        other, from the text layer or the free reader) and the words on their rows. None when there is none."""
        words = self._all_words() + self._ocr_words()
        nums = []
        for w in words:
            m = re.fullmatch(r"(?:pin)?[#:]?(\d{1,2})[:.)]?", str(w[4]).lower())
            if m:
                nums.append((int(m[1]), w))
        best = None
        for n0, w0 in nums:
            if n0 != 1:
                continue
            col, last = [w0], w0
            for n in range(2, 17):
                nxt = [w for k, w in nums if k == n and abs(w[0] - w0[0]) < 12 and w[1] > last[1]]
                if not nxt:
                    break
                last = min(nxt, key=lambda w: w[1])
                col.append(last)
            if len(col) >= 4 and (best is None or len(col) > len(best)):
                best = col
        if best is None:
            return None
        y0, y1 = best[0][1], best[-1][3]
        row = [w for w in words if w[0] >= best[0][0] - 2 and y0 - 2 <= (w[1] + w[3]) / 2 <= y1 + 2]
        x1 = max(w[2] for w in row)
        h = (y1 - y0) / len(best)
        return self._lib.Rect(best[0][0] - 12, y0 - 2.5 * h, x1 + 12, y1 + h) & self.rect

    def find_tables(self, *a, **k):
        return types.SimpleNamespace(tables=[])

    def _img(self):
        from PIL import Image
        with Image.open(io.BytesIO(self._d["png"])) as im:
            return im.convert("RGB")

    def get_pixmap(self, *a, dpi=72, clip=None, **k):
        """Cut and sized from the 150 dpi picture, with pymupdf's own pixel box (as host/replay_pymupdf.py)."""
        from PIL import Image
        full = self.rect
        clip = self._lib.Rect(clip) & full if clip is not None else full
        s, z = dpi / 72, SHEET_DPI / 72
        px = (math.floor(clip.x0 * s + 1e-3), math.floor(clip.y0 * s + 1e-3), math.ceil(clip.x1 * s - 1e-3),
              math.ceil(clip.y1 * s - 1e-3))
        size = (max(1, px[2] - px[0]), max(1, px[3] - px[1]))
        with Image.open(io.BytesIO(self._d["png"])) as im:
            part = im.convert("RGB").crop(tuple(round(v / s * z) for v in px))
            return _Pix(part.resize(size, Image.LANCZOS) if part.size != size else part)


class OwnDoc:
    def __init__(self, data, lib):
        self._data, self._lib = data, lib

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def close(self):
        pass

    def __len__(self):
        return self._data["pages"]

    def __getitem__(self, i):
        page = self._data["sent"].get(i + 1)
        if page is None:
            raise IndexError(f"page {i + 1} of a person's file was not sent")
        return OwnPage(page, i + 1, self._lib)

    def __iter__(self):
        return (self[n - 1] for n in sorted(self._data["sent"]))


def _doc_of_path(path):
    name = Path(str(path)).name
    return name[:-4] if name.startswith(PREFIX) and name.endswith(".pdf") else None


_LIB = {}


def install():
    """Wrap the PDF library the engine imports (the real pymupdf on this PC, host/replay_pymupdf.py on the host) and
    the engine's paper calls, once. A doc id that is not a person's file goes on as before."""
    if _LIB.get("done"):
        return
    lib = sys.modules.get("pymupdf")
    if lib is None:
        import pymupdf as lib  # noqa: F811
    proxy = types.ModuleType("pymupdf")
    proxy.__dict__["__getattr__"] = lambda name: getattr(lib, name)
    real_open = lib.open

    def _open(path=None, *a, **k):
        doc = _doc_of_path(path) if path is not None else None
        if doc is not None:
            if doc not in OWN:
                raise FileNotFoundError("this file's answer is over")
            return OwnDoc(OWN[doc], lib)
        return real_open(path, *a, **k)
    proxy.open = _open
    proxy.Rect = lib.Rect
    sys.modules["pymupdf"] = proxy
    _LIB.update(done=True, lib=lib)

    texts, ocr, again = docs._page_texts, docs._ocr, docs.ocr_again

    def _page_texts(doc_id):
        if doc_id in OWN:
            return {n: page_text(p) for n, p in sorted(OWN[doc_id]["sent"].items())}
        return texts(doc_id)
    _page_texts.cache_clear = texts.cache_clear
    docs._page_texts = _page_texts

    def _ocr(doc_id):
        if doc_id in OWN:
            return {str(n): p["ocr"] for n, p in OWN[doc_id]["sent"].items()}
        return ocr(doc_id)
    docs._ocr = _ocr

    def _again(doc_id, page):
        return [] if doc_id in OWN else again(doc_id, page)  # no second reading of a cut: the second AI look serves
    docs.ocr_again = _again

    from engine import present
    title, cut, info, labels = present.doc_title, present.pin_cut, present.cut_info, present._can_labels

    def _title(doc):
        return TITLE if doc in OWN or str(doc or "").startswith(PREFIX) else title(doc)
    present.doc_title = _title

    def _pin_cut(doc, page, labs, every_hit=False, cells=None):
        if doc not in OWN:
            return cut(doc, page, labs, every_hit, cells=cells)
        pg = OwnDoc(OWN[doc], lib)[page - 1]
        found = any(pg.search_for(t) for t, used in labs if used and t and len(t) >= 3)
        box = None if found or not labs else pg.table_box()
        if box is not None and box.height < 0.6 * pg.rect.height:  # no label found: the pin table, with no orange box
            img = pg._img().crop(tuple(round(v * SHEET_DPI / 72) for v in (box.x0, box.y0, box.x1, box.y1)))
            b = io.BytesIO()
            img.save(b, "PNG")
            url = docs.data_url(b.getvalue())
            INFO[url] = {"letter_pt": 0, "width_pt": round(box.width, 1), "table": True}
            return url
        keep, tmp = present.CUTS, Path(tempfile.mkdtemp(prefix="own-cut-"))
        present.CUTS = tmp
        try:
            path = cut(doc, page, labs, every_hit)
            if not path:
                return None
            name = Path(path).name
            url = docs.data_url((tmp / name).read_bytes())
            side = tmp / (Path(name).stem + ".json")
            INFO[url] = json.loads(side.read_text(encoding="utf-8")) if side.exists() else {}
            from PIL import Image
            with Image.open(tmp / name) as im:  # the whole page: pymupdf draws it at 90 dpi (engine/present.py)
                INFO[url]["whole"] = abs(im.width - pg.rect.width * 90 / 72) < 3
            return url
        finally:
            present.CUTS = keep
            shutil.rmtree(tmp, ignore_errors=True)
    present.pin_cut = _pin_cut

    def _info(path):
        return INFO.get(path) if str(path or "").startswith("data:") else info(path)
    present.cut_info = _info

    def _labels(doc, page):
        if doc not in OWN:
            return labels(doc, page)
        if not page:
            return []
        import pymupdf
        with pymupdf.open(docs.doc_path(doc)) as d:
            pg = d[page - 1]
            return [(w, True) for words in present.CAN_WORDS for w in [next((w for w in words if pg.search_for(w)), None)]
                    if w]
    present._can_labels = _labels


def cached_doc_ids():
    """Doc ids of a person's file still held anywhere after an answer (for the test that nothing is kept)."""
    held = set(OWN) | {k for k in docs.FILES if str(k).startswith(PREFIX)}
    return held


@contextmanager
def session(parsed):
    """{"a": doc id or None, "b": ...} for one answer; every trace of the files goes when it ends."""
    install()
    ids = {}
    try:
        for side in ("a", "b"):
            if side in parsed:
                doc = f"{PREFIX}{os.urandom(6).hex()}-{side}"
                OWN[doc] = parsed[side]
                docs.FILES[doc] = f"own/{doc}.pdf"
                ids[side] = doc
            else:
                ids[side] = None
        yield ids
    finally:
        for doc in ids.values():
            if doc:
                OWN.pop(doc, None)
                docs.FILES.pop(doc, None)
        INFO.clear()
        docs._page_texts.cache_clear()  # the paper caches hold no page of the file


def reader(ids, hide_held=False):
    """read_cable for one answer: a side with a person's file reads that file; any other side reads the manual we hold,
    as engine/cable.py read_cable does (rule B, two papers, included). hide_held (a local switch for the job's own
    measures only): a side with no file reads no held manual either."""
    from engine import cable

    def read(client, pair, link=None):
        docs_by = {}
        for side, s in (("inverter", "a"), ("battery", "b")):
            docs_by[s] = [ids[s]] if ids.get(s) else ([] if hide_held else cable._find_all(side, pair[side]))
        missing = [cable._name(pair[k]) for k, s in (("inverter", "a"), ("battery", "b")) if not docs_by[s]]
        if missing:
            return {"wires_answer": "papers_silent", "wires": None, "a_port": None, "b_port": None, "left_out": [],
                    "calls": [], "reason": "We hold no manual for " + " or ".join(missing) + ".",
                    "manuals": {s: (d[0] if d else None) for s, d in docs_by.items()}}
        multi = "b" if len(docs_by["b"]) > 1 else ("a" if len(docs_by["a"]) > 1 else None)
        if multi is None:
            return cable._read_one(client, pair, docs_by["a"][0], docs_by["b"][0], link)
        # rule B as in engine/cable.py read_cable: read each held paper; if their CAN pins differ, ask
        outs = [cable._read_one(client, pair, d if multi == "a" else docs_by["a"][0],
                                d if multi == "b" else docs_by["b"][0], link) for d in docs_by[multi]]
        calls = [c for o in outs for c in o.get("calls") or []]
        seen = [(o["manuals"][multi], cable._layout(o.get(f"{multi}_port")), o) for o in outs]
        layouts = []
        for _, lay, _o in seen:
            if lay and lay not in layouts:
                layouts.append(lay)
        if len(layouts) > 1:
            return {"wires_answer": "choose_paper", "wires": None, "a_port": None, "b_port": None, "left_out": [],
                    "settings": [], "calls": calls, "manuals": {multi: docs_by[multi]},
                    "paper_outs": {d: dict(o, calls=[]) for d, lay, o in seen if lay},
                    "paper_choice": {"side": multi, "say": cable.SAY_PICK_PAPER, "papers": [
                        {"doc": d, "date": cable._date(d), "can_h": lay[0], "can_l": lay[1],
                         "page": o[f"{multi}_port"]["page"]} for d, lay, o in seen if lay]}}
        best = next((o for _, lay, o in seen if lay), outs[0])
        return dict(best, calls=calls)
    return read


# The page choice app/own.js makes, written here with the engine's own functions: tests/test_own_js.py checks that the
# browser's choice is this one, page for page.

def search_text(layer, ocr_words):
    """One page's search text as engine/docs.py search_texts makes it: the text layer, then the free reader's words
    the layer does not have (case not minded, each once)."""
    have = {t.lower() for t in layer.split()}
    extra = []
    for t in " ".join(str(w[0]) for w in ocr_words or []).split():
        if t.lower() not in have:
            have.add(t.lower())
            extra.append(t)
    return (layer + " " + " ".join(extra)).strip() if extra else layer


def choose_pages(texts, side):
    """The pages a side sends, from {page: search text} of the whole file: the reader's top pages with their next
    pages (engine/cable.py _read_one); for the inverter also the next ranked pages and the pages beside the sent ones,
    which engine/cable.py _wrong_port_again may read. At most MAX_PAGES_SENT, most needed first."""
    from engine.cable import PAGES_PER_MANUAL, with_next_pages
    from engine.pages import rank_pages
    top = [p for p, _ in rank_pages(texts, top=PAGES_PER_MANUAL)]
    want = with_next_pages(None, top, texts)
    if side == "a":
        want = want + [p for p, _ in rank_pages(texts, top=2 * PAGES_PER_MANUAL)] + \
            [q for p in want for q in (p - 1, p + 1) if q in texts]
    return sorted(list(dict.fromkeys(want))[:MAX_PAGES_SENT])


def prints_can_pins(texts):
    """True when some page names the CAN port: the word CAN in capitals, or a CAN-H or CAN-L label (text layer or the
    free reader). Not "both labels on one page": that refused 5 of the 59 practice papers, among them the papers of
    rows F12, G03 and G04, which the reader answered right (tools/own_measure.py, 29 Dec 2026)."""
    import re
    from engine.schema import text_signals
    return any(re.search(r"\bCAN\b", t) or {"CANH", "CANL"} & text_signals(t) for t in texts.values())
