"""On the host: stands in for the pymupdf module and answers each paper call from the record made on this PC
(host/paper_calls.py, host/record_pymupdf.py). A call the record does not hold raises NotPacked; the app then shows
less (no cut, no second reader, so no cable), never a guess."""
import json
from pathlib import Path

from paper_calls import key

RECORD = {}
SHEETS = Path("sheet")
BLOBS = None  # the folder of the recorded pictures (on the PC: dist/host/public/_p)
READ = None  # on the host: reads one picture by its name through the ASSETS binding (host/entry.py)


class NotPacked(LookupError):
    pass


def load(path, blobs):
    global BLOBS, SHEETS
    import gzip
    RECORD.update(json.loads(gzip.decompress(Path(path).read_bytes()).decode("utf-8")))
    BLOBS = Path(blobs)
    SHEETS = Path(path).parent / "sheet"


def _bytes(v):
    if READ is not None:
        return READ(v["blob"])
    return (BLOBS / (v["blob"] + ".bin")).read_bytes()


def _get(k):
    if k not in RECORD:
        raise NotPacked(k[:200])
    return RECORD[k]


def _value(v):
    if isinstance(v, dict) and set(v) == {"rect"}:
        return Rect(v["rect"])
    if isinstance(v, list):
        return [_value(x) for x in v]
    if isinstance(v, dict):
        return {k: _value(x) for k, x in v.items()}
    return v


class Rect:
    def __init__(self, *a):
        if len(a) == 1:
            a = tuple(a[0])
        self.x0, self.y0, self.x1, self.y1 = (float(x) for x in a)

    width = property(lambda s: max(s.x1 - s.x0, 0.0))
    height = property(lambda s: max(s.y1 - s.y0, 0.0))

    def get_area(self):
        return self.width * self.height

    def __iter__(self):
        return iter((self.x0, self.y0, self.x1, self.y1))

    def __getitem__(self, i):
        return (self.x0, self.y0, self.x1, self.y1)[i]

    def __len__(self):
        return 4

    def __eq__(self, o):
        return tuple(self) == tuple(Rect(o)) if o is not None else False

    def __and__(self, o):
        o = Rect(o)
        r = Rect(max(self.x0, o.x0), max(self.y0, o.y0), min(self.x1, o.x1), min(self.y1, o.y1))
        return r if r.x0 < r.x1 and r.y0 < r.y1 else Rect(0, 0, 0, 0)

    def __or__(self, o):
        o = Rect(o)
        return Rect(min(self.x0, o.x0), min(self.y0, o.y0), max(self.x1, o.x1), max(self.y1, o.y1))

    def contains(self, o):
        o = Rect(o)
        return self.x0 <= o.x0 and self.y0 <= o.y0 and o.x1 <= self.x1 and o.y1 <= self.y1

    def intersects(self, o):
        o = Rect(o)
        return self.x0 < o.x1 and o.x0 < self.x1 and self.y0 < o.y1 and o.y0 < self.y1 and o.get_area() > 0

    def __repr__(self):
        return f"Rect{tuple(self)}"


class _Table:
    def __init__(self, t):
        self.bbox = tuple(t["bbox"])
        self.col_count = t["col_count"]
        self.cells = [tuple(c) if c else None for c in t["cells"]]
        self.rows = [type("Row", (), {"cells": [tuple(c) if c else None for c in r]})() for r in t["rows"]]


class _Pix:
    def __init__(self, k):
        self._k = k

    def tobytes(self, fmt="png"):
        return _bytes(_get(self._k + "|tobytes|" + fmt))

    @property
    def samples(self):
        return _bytes(_get(self._k + "|samples"))

    width = property(lambda s: _get(s._k + "|samples")["w"])
    height = property(lambda s: _get(s._k + "|samples")["h"])


SHEET_KINDS = ((".150.png", 150), (".png", 220))  # 16 colours: pages of manuals at 150 dpi (engine/present.py cuts at
                                                # 150), pages of lists at 220 dpi (tools/cut_rows.py cuts at 220)


def sheet_of(doc, n):
    """(file, dpi) of the page's sheet, or (None, None)."""
    for ext, dpi in SHEET_KINDS:
        f = SHEETS / f"{doc}-p{n + 1}{ext}"
        if f.is_file():
            return f, dpi
    return None, None


class _CropPix:
    """A picture of part of a page, cut from the page's sheet (a 150 dpi picture packed for pages that print pin
    names, or of a list), for a cut the PC never made. Same size as pymupdf would make it; the pixels are the
    sheet's."""

    def __init__(self, img):
        self._img = img.convert("RGB")
        self.width, self.height = self._img.size

    @property
    def samples(self):
        return self._img.tobytes()

    def tobytes(self, fmt="png"):
        import io
        b = io.BytesIO()
        self._img.save(b, "PNG")
        return b.getvalue()


def _sheet_pix(doc, n, dpi, clip, page_rect):
    f, sheet_dpi = sheet_of(doc, n)
    if f is None:
        raise NotPacked(f"no sheet for {doc} page {n + 1}")
    from PIL import Image
    import math
    clip = Rect(clip) & page_rect if clip is not None else page_rect
    s, z = dpi / 72, sheet_dpi / 72
    # pymupdf's own pixel box: every pixel the clip touches (floor at the start, ceil at the end)
    px = (math.floor(clip.x0 * s + 1e-3), math.floor(clip.y0 * s + 1e-3), math.ceil(clip.x1 * s - 1e-3),
          math.ceil(clip.y1 * s - 1e-3))
    size = (max(1, px[2] - px[0]), max(1, px[3] - px[1]))
    with Image.open(f) as im:
        part = \
            im.convert("RGB").crop(tuple(round(v / s * z) for v in px))
        return _CropPix(part.resize(size, Image.LANCZOS) if part.size != size else part)


def _fold(t):
    return " ".join(str(t).lower().split())


# Helvetica's letter widths (thousandths of the type size), the common case in makers' manuals; a letter not here
# counts 556. Used only to place a part of a word.
_WIDTHS = {**{c: 667 for c in "ABEKPSVXY"}, **{c: 722 for c in "CDHNRUw"}, **{c: 778 for c in "GOQ"},
           **{c: 611 for c in "FTZ"}, "I": 278, "J": 500, "L": 556, "M": 833, "W": 944, "m": 833,
           **{c: 222 for c in "ijl"}, **{c: 278 for c in "ft ,.:;/!|"}, **{c: 333 for c in "r-()[]"},
           **{c: 500 for c in "ckvxyz"}, "_": 556}


def _width(ch):
    return _WIDTHS.get(ch, 556)


def search_words(words, needle):
    """pymupdf's search_for, read from the page's words: every place the text stands, case not minded, over up to 6
    words in a row. The box holds only the matching letters: a part of a word is measured by its share of the word's
    letters (pymupdf measures each letter; seen 1 to 4 pt apart)."""
    want = _fold(needle)
    if not want:
        return []
    out = []
    i = 0
    while i < len(words):
        for j in range(i, min(i + 6, len(words))):
            text = _fold(" ".join(w[4] for w in words[i:j + 1]))
            at = text.find(want)
            if at < 0:
                continue
            if j > i and want in _fold(" ".join(w[4] for w in words[i + 1:j + 1])):
                break  # the text starts in a later word: that word's own turn finds it
            end, pos, box = at + len(want), 0, None
            for w in words[i:j + 1]:
                t = _fold(w[4])
                a, b = max(at, pos), min(end, pos + len(t))
                if a < b:
                    x0, x1 = w[0], w[2]
                    raw = " ".join(str(w[4]).split())
                    edge = [0.0]
                    for ch in raw:
                        edge.append(edge[-1] + _width(ch))
                    k = (x1 - x0) / (edge[-1] or 1)
                    part = Rect(x0 + edge[a - pos] * k, w[1], x0 + edge[b - pos] * k, w[3])
                    box = part if box is None else box | part
                pos += len(t) + 1
            out.append(box)
            i = j
            break
        i += 1
    return out


class _Page:
    def __init__(self, doc, n):
        self._doc, self._n = doc, n

    def _v(self, method, a=(), k=None):
        return _value(_get(key(self._doc, self._n, method, a, k)))

    @property
    def rect(self):
        return self._v("rect")

    def get_text(self, *a, **k):
        v = self._v("get_text", a, k)
        if a and a[0] == "words":
            return [tuple(w) for w in v]
        return v

    def get_image_info(self, *a, **k):
        return self._v("get_image_info", a, k)

    def search_for(self, *a, **k):
        try:
            return self._v("search_for", a, k)
        except NotPacked:  # a label the PC never searched: found in the page's own words (pages with a sheet only)
            return search_words(self._v("get_text", ("words",)), a[0])

    def find_tables(self, *a, **k):
        return type("Tables", (), {"tables": [_Table(t) for t in _get(key(self._doc, self._n, "find_tables", a, k))]})()

    def get_pixmap(self, *a, **k):
        k0 = key(self._doc, self._n, "get_pixmap", a, k)
        if k0 + "|samples" in RECORD or k0 + "|tobytes|png" in RECORD:
            return _Pix(k0)
        return _sheet_pix(self._doc, self._n, k.get("dpi", 72), k.get("clip"), self.rect)


class _Doc:
    def __init__(self, name):
        self._name = name
        self._len = _get(key(name, None, "len"))

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def close(self):
        pass

    def __len__(self):
        return self._len

    def __getitem__(self, i):
        return _Page(self._name, i)

    def __iter__(self):
        return (self[i] for i in range(self._len))


def open(path, *a, **k):  # noqa: A001  (the name pymupdf uses)
    return _Doc(Path(str(path)).name)
