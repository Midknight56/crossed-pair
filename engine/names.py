"""Compare the name the list prints with the name the person typed.

    name_diff(printed, typed) -> {"kind", "why", "printed_marks", "typed_marks"}

kind "same": the same letters and numbers (case, spaces and dashes do not count). The person still confirms.
kind "other_model": a number or a code with a number differs. The app never offers "yes" for that row:
    a code of the same shape with other digits ("SG04LP1" against "SG03LP1", "G2" against "G3"), a code with a
    number on each side that the other side does not print ("SH5.0RT" against "SH5.0RS"), or a size
    on the nameplate outside what the list prints ("ET 5-10" against "GW15K-ET").
    Since the sealed name rows (25 Dec 2026, 1:35 PM) also: two sales regions that differ (EU against US),
    and a code with a number that only the list prints ("-SM2").
kind "words": everything else (a word more or less, a family, a range, a brand row). The person is asked.
The marks are (start, end) spans of letters that differ, for the screen.
"""
import difflib
import re

UNITS = ("kwh", "kva", "kw", "va", "k", "w", "v")
_TOKEN = re.compile(r"[A-Za-z0-9.]+")
_RANGE = re.compile(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s*(kw|k)?\s*(?:~|-|to)\s*(\d+(?:\.\d+)?)\s*(kw|k)?(?![0-9.])", re.I)
_NUM = re.compile(r"^(\d+(?:\.\d+)?)(" + "|".join(UNITS) + r")?$", re.I)


def compact(s):
    return re.sub(r"[^0-9a-z]", "", str(s).lower())


def _sizes(text):
    """The sizes in a name: ranges (lo, hi) and single numbers (n, n). Codes with letters are not sizes."""
    out = []
    rest = text
    for m in _RANGE.finditer(text):
        out.append((float(m.group(1)), float(m.group(3))))
        rest = rest.replace(m.group(0), " ")
    for tok in re.split(r"[^A-Za-z0-9.]+", rest):
        m = _NUM.match(tok.strip("."))
        if m:
            v = float(m.group(1))
            out.append((v, v))
            continue
        k = re.search(r"(?<![\d.])(\d+(?:\.\d+)?)(kw|k)$", tok, re.I)  # "GW15K": a brand code, then the size
        if not k:
            k = re.search(r"(?<=[A-Za-z])(\d+\.\d+)()$", tok)  # "SBS6.0": a code, then a size with a point
        if not k:
            # "6.0H", "6TL", "12000T": a size, then letters
            k = re.match(r"^(\d+\.\d+|\d{2,}(?=[A-Za-z])|\d+(?=tl|h\b))()", tok, re.I)
        if k:
            v = float(k.group(1))
            out.append((v, v))
    return out


def _codes(text):
    """Tokens with letters and digits that are not a size with a unit: SG04LP1, G2, 8.0H, 1Play, 6TL."""
    out = []
    for tok in _TOKEN.findall(text):
        tok = tok.strip(".")
        if re.search(r"[A-Za-z]", tok) and re.search(r"\d", tok) and not _NUM.match(tok):
            out.append(tok)
    return out


REGIONS = {"EU", "US", "AU", "UK", "BE", "ZA", "IN", "BR", "MX", "JP", "CN", "LA", "NA", "SA"}


def _regions(text):
    """Sales region codes printed as their own dash piece of a name: SUN-5K-SG01LP1-EU, -US, -AU."""
    return {p.upper() for p in re.split(r"[-\s/]+", text) if p.upper() in REGIONS}


def _skeleton(code):
    return re.sub(r"[\d.]+", "#", code.lower())


def _fits(value, lo, hi):
    return any(lo - 1e-9 <= value * f <= hi + 1e-9 for f in (1, 1000, 0.001))


def _marks(a, b):
    """Spans of a and b that differ, case and separators ignored."""
    sm = difflib.SequenceMatcher(None, a.lower(), b.lower(), autojunk=False)
    pa, pb = [], []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        if re.search(r"[0-9A-Za-z]", a[i1:i2]):
            pa.append((i1, i2))
        if re.search(r"[0-9A-Za-z]", b[j1:j2]):
            pb.append((j1, j2))
    return pa, pb


_FOOTNOTE = re.compile(r"(?<=[A-Za-z0-9])\(\d\)")  # "SBS6.0-10(1)", "HHT series(2)": a note mark, not a size


def _same_code(a, b):
    """Two codes are one when equal, or when one is the other plus a size ("EH3P10K" is "EH3P" at 10 kW)."""
    a, b = compact(a), compact(b)
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    return long_.startswith(short) and re.fullmatch(r"\d+(?:\.\d+)?(?:kw|k)?", long_[len(short):]) is not None


def name_diff(printed, typed):
    printed, typed = str(printed), str(typed)
    pm, tm = _marks(printed, typed)  # the marks are on the name as printed, footnote marks and all
    printed = _FOOTNOTE.sub("", printed)
    if compact(printed) == compact(typed):
        return {"kind": "same", "why": "the same name", "printed_marks": [], "typed_marks": []}
    # a code of the same shape with other digits: another model
    tcodes = _codes(typed)
    for c in _codes(printed):
        if any(_same_code(c, t) for t in tcodes):
            continue
        rival = next((t for t in tcodes if _skeleton(t) == _skeleton(c)), None)
        if rival:
            return {"kind": "other_model", "why": f"the list prints {c}, the nameplate {rival}",
                    "printed_marks": pm, "typed_marks": tm}
    # a code with a number that only the list prints, and one that only the nameplate has: they cannot both be
    # this model ("SH5.0RT" against "SH5.0RS", "EUG1" against "USG1"; work rows A145, A165, A182)
    pcodes = _codes(printed)
    only_p = [c for c in pcodes if not any(_same_code(c, t) for t in tcodes)]
    only_t = [t for t in tcodes if not any(_same_code(c, t) for c in pcodes)]
    if only_p and only_t:
        return {"kind": "other_model", "why": f"the list prints {only_p[0]}, the nameplate {only_t[0]}",
                "printed_marks": pm, "typed_marks": tm}
    # both names print a sales region, and they differ: another model (sealed name row N057, EU against US).
    # A region that only one side prints may differ: it stays "words".
    pr, tr = _regions(printed), _regions(typed)
    if pr and tr and not (pr & tr):
        return {"kind": "other_model", "why": f"the list prints the region {sorted(pr)[0]}, the nameplate {sorted(tr)[0]}",
                "printed_marks": pm, "typed_marks": tm}
    # the list prints a code with a number that the nameplate does not have at all: another model (sealed name row
    # N060, "-SM2"). The other way round (only the nameplate has the extra code) stays "words".
    # A code whose number is a size the nameplate holds is the short name with its size ("SBS6.0" for
    # "Sunny Boy Storage 6.0-10"), not an extra code.
    tsz = _sizes(typed)
    extra = [c for c in only_p if not any(_fits(float(n), lo, hi) for n in re.findall(r"\d+(?:\.\d+)?", c)
                                          for lo, hi in tsz)]
    if extra and not only_t:
        return {"kind": "other_model", "why": f"the list prints {extra[0]}, the nameplate has no such code",
                "printed_marks": pm, "typed_marks": tm}
    # a size on the nameplate that no printed size holds, while a printed size finds no match
    ps, ts = _sizes(printed), _sizes(typed)
    free_p = [p for p in ps if not any(_fits(t[0], *p) for t in ts)]
    free_t = [t for t in ts if not any(_fits(t[0], *p) for p in ps)]
    if free_p and free_t:
        def show(r):
            return f"{r[0]:g}" if r[0] == r[1] else f"{r[0]:g} to {r[1]:g}"
        return {"kind": "other_model",
                "why": f"the list prints the size {show(free_p[0])}, the nameplate {show(free_t[0])}",
                "printed_marks": pm, "typed_marks": tm}
    return {"kind": "words", "why": "the names differ in words, not in numbers", "printed_marks": pm, "typed_marks": tm}
