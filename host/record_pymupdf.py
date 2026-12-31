"""On this PC only: a stand-in for the pymupdf module that calls the real one and writes down each call (see
host/paper_calls.py). Install with install(record) before the engine opens a paper."""
import hashlib
import sys
from pathlib import Path

from host.paper_calls import key, rect_t


def _plain(v):
    if hasattr(v, "x0") and hasattr(v, "y1"):
        return {"rect": rect_t((v.x0, v.y0, v.x1, v.y1))}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items() if not isinstance(x, (bytes, bytearray))}
    return v


BLOBS = {}  # sha256 -> bytes; written as files beside the record (no base64: the size limit counts every byte)


def _blob(b):
    h = hashlib.sha256(b).hexdigest()[:24]
    BLOBS[h] = b
    return h


class _Pix:
    def __init__(self, real, rec, k):
        self._real, self._rec, self._k = real, rec, k
        self.width, self.height = real.width, real.height

    def tobytes(self, fmt="png"):
        b = self._real.tobytes(fmt)
        self._rec[self._k + "|tobytes|" + fmt] = {"blob": _blob(b)}
        return b

    @property
    def samples(self):  # raw pixels for a new cut on this PC; the host gets the finished cut file instead
        return self._real.samples


class _Tables:
    def __init__(self, tables):
        self.tables = tables


class _Page:
    def __init__(self, real, doc, n, rec):
        self._real, self._doc, self._n, self._rec = real, doc, n, rec

    def _call(self, method, args, kw, value):
        # the first answer stays: pymupdf's table finder can answer a page otherwise later in one run (deye-0133 page
        # 2 gave a second table), and a fresh run on the PC gives the first answer
        self._rec.setdefault(key(self._doc, self._n, method, args, kw), _plain(value))
        return value

    @property
    def rect(self):
        return self._call("rect", (), {}, self._real.rect)

    def get_text(self, *a, **k):
        return self._call("get_text", a, k, self._real.get_text(*a, **k))

    def get_image_info(self, *a, **k):
        return self._call("get_image_info", a, k, self._real.get_image_info(*a, **k))

    def search_for(self, *a, **k):
        return self._call("search_for", a, k, self._real.search_for(*a, **k))

    def find_tables(self, *a, **k):
        ts = self._real.find_tables(*a, **k).tables
        plain = [{"bbox": list(t.bbox), "col_count": t.col_count, "cells": [list(c) if c else None for c in t.cells],
                  "rows": [[list(c) if c else None for c in r.cells] for r in t.rows]} for t in ts]
        self._call("find_tables", a, k, plain)
        return _Tables(ts)

    def get_pixmap(self, *a, **k):
        return _Pix(self._real.get_pixmap(*a, **k), self._rec, key(self._doc, self._n, "get_pixmap", a, k))


class _Doc:
    def __init__(self, real, name, rec):
        self._real, self._name, self._rec = real, name, rec
        rec[key(name, None, "len")] = len(real)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self._real.close()

    def close(self):
        self._real.close()

    def __len__(self):
        return len(self._real)

    def __getitem__(self, i):
        return _Page(self._real[i], self._name, i, self._rec)

    def __iter__(self):
        return (self[i] for i in range(len(self._real)))


class Recorder:
    def __init__(self, real, rec):
        self._real, self.rec = real, rec
        self.Rect = real.Rect

    def open(self, path, *a, **k):
        return _Doc(self._real.open(path, *a, **k), Path(str(path)).name, self.rec)

    def __getattr__(self, name):
        return getattr(self._real, name)


def install(rec):
    import pymupdf
    real = sys.modules.get("_real_pymupdf") or pymupdf
    sys.modules["_real_pymupdf"] = real
    stand_in = Recorder(real, rec)
    sys.modules["pymupdf"] = stand_in
    from engine import table
    table.pymupdf = stand_in  # engine/table.py imports pymupdf once, at the top
    return stand_in
