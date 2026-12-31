"""The calls the engine makes on a paper (the PDF library pymupdf), as keys and plain values.

On this PC, Recorder wraps the real pymupdf and writes down every call and its answer. On the host there is no PDF
program and no PDF, so host/replay_pymupdf.py answers the same calls from that record.
The engine's own code is the same in both places, byte for byte."""
import json

ND = 4  # rectangle numbers are rounded to 4 places in a key; the same float math gives the same key on both sides


def _num(x):
    return round(float(x), ND)


def rect_t(r):
    return [_num(r[0]), _num(r[1]), _num(r[2]), _num(r[3])]


def norm(v):
    """A call's arguments as plain JSON: a rectangle becomes 4 rounded numbers."""
    if hasattr(v, "x0") and hasattr(v, "y1"):
        return {"rect": rect_t((v.x0, v.y0, v.x1, v.y1))}
    if isinstance(v, (list, tuple)):
        return [norm(x) for x in v]
    if isinstance(v, dict):
        return {k: norm(x) for k, x in sorted(v.items())}
    if isinstance(v, float):
        return _num(v)
    return v


def key(doc, page, method, args=(), kw=None):
    return json.dumps([doc, page, method, norm(list(args)), norm(kw or {})], separators=(",", ":"))
