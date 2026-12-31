"""Build the host program on this PC. No deploy.

    python tools/build_host.py          -> dist/host/ (git ignores dist/), docs/HOST-BUILD.md

The host has no PDF program and no PDFs. So this tool runs the app's own steps here with the real pymupdf wrapped
by host/record_pymupdf.py, and writes down every paper call and its answer. On the host, host/replay_pymupdf.py
answers the same calls from that record, and the engine's code is copied unchanged. What is recorded:
  - the 13 app rows (tools/cable_test.py ROWS) through both steps of the page, with no AI call (host/flow.py); the
    messages' hashes are kept in results/host/pc-messages.json for the proof of point 7;
  - for every paper the app holds: the pages the reader can send (tools/pack_host.py manual_pages; every page of a
    list), as the exact PNG bytes the reader sends; the words of those pages; and on each page that prints CAN-H and
    CAN-L, the second reader's own pictures and cut, and the page cuts for the person.
Pictures for people's eyes (row pictures, cuts) are stored as WebP under their old names; pictures for the
AI stay as the same bytes, as static files under /_p/ that only the program reads (host/paths.py answers 404 to
every address there). Everything else stays in the program's private part.
"""
import gzip
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

OUT = ROOT / "dist" / "host"
SRC = OUT / "src"
DATA = SRC / "data"
RAW = ROOT / "data" / "raw"
LIMIT = 45 * 2 ** 20  # by the tool's own table; Cloudflare refused 60.22 MiB there (its limit is 64)
PICTURES = OUT / "public" / "_p"  # the page pictures the AI reads: static files only our code reads
V5_RUN = ROOT / "results" / "cable-test" / "live-20261228-214738.jsonl"  # version 5 on the app rows: the saved replies


def setup_data():
    from engine import cable, docs
    from tools import dev_server  # noqa: F401  (registers the practice manuals the app shows)
    from tools.cable_test import ROWS, pair_of
    from tools.first_test import BYD_FAMILY, LISTS_BY_MAKER
    from engine import present
    for doc, rel in present.PRINTED_COPY.items():  # a web page held as text has a PDF print beside it: its cut
        docs.FILES.setdefault(f"{doc}-print", rel)  # comes from the print (engine/present.py print_cut)
    replies = {}
    for line in V5_RUN.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        replies[r["row"]] = r["out"].get("raw_text") or "{}"
    rows = {rid: {"pair": dict(pair_of(row), id=rid)} for rid, row in ROWS.items()}
    for f in sorted((ROOT / "app" / "examples").glob("*.json")):  # the two answers the page opens itself
        ex = json.loads(f.read_text(encoding="utf-8"))           # (the Victron paper of example 1 was never compared)
        raw = ((ex.get("answer") or {}).get("cable") or {}).get("raw_text")
        if raw and not f.name.endswith(".held.json"):
            rid = "EX-" + f.stem
            rows[rid] = {"pair": {"id": rid, "inverter": ex["ask"]["inverter"], "battery": ex["ask"]["battery"]}}
            replies[rid] = raw
    return {"FILES": dict(docs.FILES), "COVERS": {k: list(v) for k, v in cable.COVERS.items()},
            "LEAVE_OUT": dict(cable.LEAVE_OUT), "LISTS_BY_MAKER": LISTS_BY_MAKER,
            "BYD_FAMILY": {k: list(v) for k, v in BYD_FAMILY.items()},
            "HASHES": {Path(f).name: docs._file_hash(str(docs.doc_path(d))) for d, f in docs.FILES.items()
                       if docs.doc_path(d).exists()},
            "ROWS": rows,
            "REPLIES": replies}


def clear_caches():
    from engine import docs
    for f in (docs._page_texts, docs._ocr_pages, docs.words_path):
        getattr(f, "cache_clear", lambda: None)()


def can_pages(doc, pages):
    from engine import docs
    from engine.schema import text_signals
    texts = docs.search_texts(doc)
    return [p for p in pages if {"CANH", "CANL"} <= text_signals(texts.get(p, ""))]


def record(setup):
    from host import record_pymupdf
    from host.flow import same_messages
    rec = {}
    record_pymupdf.install(rec)
    clear_caches()
    from engine import docs, present, table, witness
    from tools import pack_host
    from engine import rowview
    used = set()

    def keep(f):
        def run(*a, **k):
            out = f(*a, **k)
            path = out[0] if isinstance(out, tuple) else out
            if path:
                used.add(Path(path).name)
            return out
        run.__wrapped__ = f
        return run
    present.pin_cut, rowview._cut = keep(present.pin_cut), keep(rowview._cut)  # every cut the app serves, no old ones
    with tempfile.TemporaryDirectory() as tmp:
        pc = same_messages(setup, tmp, time.time)
    present.pin_cut, rowview._cut = present.pin_cut.__wrapped__, rowview._cut.__wrapped__
    manuals, lists = pack_host.held_docs()
    reach = {}
    for doc in manuals + lists:
        docs.page_count(doc)
        docs.search_texts(doc)
        if docs.is_text(doc):
            continue
        pages = (pack_host.manual_pages(doc, setup["COVERS"][doc][0]) if doc in manuals
                 else list(range(1, docs.page_count(doc) + 1)))
        reach[doc] = pages
        for p in pages:
            docs.page_pngs(doc, p, 110)
            witness.page_words(doc, p)
        if doc in lists:
            table.tables_of(doc)
        for p in can_pages(doc, pages):
            witness.pictures(doc, p)
            witness.page_cut_png(doc, p)
            present.pin_cut(doc, p, [])
            present.pin_cut(doc, p, present._can_labels(doc, p))
    sheets = record_sheets(setup, manuals, reach)
    fresh_tables(rec, [(str(docs.doc_path(d)), p) for d, p in sheet_pages(setup, manuals, reach)])
    sheets.update(record_list_sheets(lists))
    return rec, record_pymupdf.BLOBS, pc, reach, sheets, used


PIN_NAMES = {"CANH", "CANL", "RS485A", "RS485B"}


def sheet_pages(setup, manuals, reach):
    """The pages a live answer may cut: every page the reader can be sent that prints a CAN or RS485 pin name, and
    every page of a printed copy. Only such a page can hold the pin table the reader names (a cable needs both
    makers' pin names, and the second reader must find them on that page)."""
    from engine import docs
    from engine.schema import text_signals
    out = []
    for doc in manuals:
        texts = docs.search_texts(doc)
        out += [(doc, p) for p in reach.get(doc, []) if text_signals(texts.get(p, "")) & PIN_NAMES]
    for doc in setup["FILES"]:
        if doc.endswith("-print"):
            out += [(doc, p) for p in range(1, docs.page_count(doc) + 1)]
    return out


def record_sheets(setup, manuals, reach):
    """For each sheet page: its words, lines and tables through the recorder (the host cuts with them), and a 150 dpi
    picture of the whole page in 16 colours (the host cuts the picture from it)."""
    import io
    import pymupdf  # the recorder (host/record_pymupdf.py install)
    from PIL import Image
    from engine import docs
    real = sys.modules["_real_pymupdf"]
    sheets = {}
    for doc, p in sheet_pages(setup, manuals, reach):
        path = docs.doc_path(doc)
        with pymupdf.open(path) as d:
            pg = d[p - 1]
            pg.rect
            pg.get_text("words")
            pg.get_text("dict")
            try:
                pg.find_tables()
            except Exception:  # noqa: BLE001  pymupdf's table finder fails on some pages; engine/present.py too
                pass
        with real.open(path) as d:
            pix = d[p - 1].get_pixmap(dpi=150)
            b = io.BytesIO()
            Image.frombytes("RGB", (pix.width, pix.height), pix.samples).quantize(16).save(b, "PNG", optimize=True)
            sheets[f"{Path(str(path)).name}-p{p}.150.png"] = b.getvalue()
    return sheets


FRESH = r"""
import json, sys
import pymupdf
out = []
for path, page in json.loads(sys.stdin.read()):
    with pymupdf.open(path) as d:
        try:
            ts = d[page - 1].find_tables().tables
        except Exception:
            ts = None
        out.append(None if ts is None else [{"bbox": list(t.bbox), "col_count": t.col_count,
            "cells": [list(c) if c else None for c in t.cells],
            "rows": [[list(c) if c else None for c in r.cells] for r in t.rows]} for t in ts])
print(json.dumps(out))
"""


def fresh_tables(rec, pages):
    """pymupdf's table finder answers some pages otherwise late in a long run than in a fresh one (seen 29 Dec 2026:
    Luxpower SNA page 15, Discover page 39, UZ page 12; no trigger found). The record keeps what a fresh run finds,
    one fresh run per page, as a newly started app sees it."""
    from host.paper_calls import key
    for path, page in pages:
        r = subprocess.run([sys.executable, "-c", FRESH], input=json.dumps([[path, page]]), capture_output=True,
                           text=True, encoding="utf-8")
        got = json.loads(r.stdout.strip().splitlines()[-1])[0]
        if got is not None:
            rec[key(Path(path).name, page - 1, "find_tables", (), {})] = got


def record_list_sheets(lists):
    """Every page of a list: its words and lines through the recorder, and a 220 dpi picture in 16 colours (3.6 MiB
    for 29 pages; WebP was 5.8), so the host can cut any row of it (tools/cut_rows.py), not only the rows the PC cut."""
    import io
    import pymupdf
    from PIL import Image
    from engine import docs
    real = sys.modules["_real_pymupdf"]
    out = {}
    for doc in lists:
        if docs.is_text(doc):
            continue
        path = docs.doc_path(doc)
        with pymupdf.open(path) as d, real.open(path) as r:
            for p in range(1, len(d) + 1):
                pg = d[p - 1]
                pg.rect
                pg.get_text("words")
                pg.get_text("dict")
                pix = r[p - 1].get_pixmap(dpi=220)
                b = io.BytesIO()
                Image.frombytes("RGB", (pix.width, pix.height), pix.samples).quantize(16).save(b, "PNG", optimize=True)
                out[f"{Path(str(path)).name}-p{p}.png"] = b.getvalue()
    return out


def webp(src, dst):
    from PIL import Image
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im.save(dst, "WEBP", quality=82, method=6)  # stored under the .png name; served as image/webp


def write_words(doc, reach, setup):
    """The free reader's words: whole for the pages the host may cut or check, the bare words elsewhere (the page
    search only joins the words, engine/docs.py ocr_texts)."""
    from engine import docs
    path = docs.words_path(doc)
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    keep = set(reach.get(doc, []))
    data["pages"] = {p: (ws if int(p) in keep else [[w[0]] for w in ws]) for p, ws in data["pages"].items()}
    out = DATA / "raw" / "words" / (path.name + ".gz")  # packed small; host/entry.py reads it (docs._ocr)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9, mtime=0))


def build():
    setup = setup_data()
    rec, blobs, pc, reach, sheets, used = record(setup)
    if OUT.exists():
        shutil.rmtree(OUT)
    (DATA / "paper").mkdir(parents=True)
    (DATA / "paper" / "record.json.gz").write_bytes(gzip.compress(json.dumps(rec, separators=(",", ":")).encode("utf-8"), 9,
                                                                 mtime=0))
    (DATA / "paper" / "sheet").mkdir(parents=True)
    for name, b in sheets.items():
        (DATA / "paper" / "sheet" / name).write_bytes(b)
    (DATA / "setup.json").write_text(json.dumps(setup, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    from engine import docs
    for doc, f in setup["FILES"].items():  # the paper's name stands in its place; a text paper comes whole
        dst = DATA / "raw" / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        if f.endswith(".txt"):
            shutil.copy(docs.doc_path(doc), dst)
        else:
            dst.write_bytes(b"")
        write_words(doc, reach, setup)
    shutil.copytree(RAW / "words-again", DATA / "raw" / "words-again")
    for f in ("lists.json", "manuals.json", "link_ok.json"):  # the lists' and manuals' own facts, the checked links
        shutil.copy(ROOT / "data" / f, DATA / f)
    import re
    for f in (ROOT / "app" / "examples").glob("*.json"):  # the saved examples name their cuts themselves
        used |= {Path(m).name for m in re.findall(r"/cuts/[^\"]+\.png", f.read_text(encoding="utf-8"))}
    used = {n for n in used if (RAW / "cuts" / n).exists()}
    for name in sorted(used):  # only the cuts the app served while recording; the host makes any other one itself
        webp(RAW / "cuts" / name, DATA / "raw" / "cuts" / name)
        side = RAW / "cuts" / (Path(name).stem + ".json")
        if side.exists():
            shutil.copy(side, DATA / "raw" / "cuts" / side.name)
    for lid in reach:
        for f in (RAW / "rows" / lid).glob("*.png") if (RAW / "rows" / lid).exists() else []:
            webp(f, DATA / "raw" / "rows" / lid / f.name)
    shutil.copytree(ROOT / "engine", SRC / "engine", ignore=shutil.ignore_patterns("__pycache__"))
    (SRC / "tools").mkdir()
    (SRC / "tools" / "__init__.py").write_text("", encoding="utf-8")
    shutil.copy(ROOT / "tools" / "cut_rows.py", SRC / "tools" / "cut_rows.py")  # the row cutter, unchanged
    for f in ("paper_calls.py", "replay_pymupdf.py", "boot.py", "flow.py", "entry.py", "paths.py"):
        shutil.copy(ROOT / "host" / f, SRC / f)
    for f in ("pyproject.toml", "wrangler.jsonc"):
        shutil.copy(ROOT / "host" / f, OUT / f)
    shutil.copytree(ROOT / "app", OUT / "public", ignore=shutil.ignore_patterns("mockups", "*.md"))
    PICTURES.mkdir()
    for h, b in blobs.items():
        (PICTURES / f"{h}.bin").write_bytes(b)
    out = ROOT / "results" / "host" / "pc-messages.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(pc, indent=1), encoding="utf-8")
    return pc


def sizes():
    parts = {"pictures the AI reads (exact bytes; static files under /_p/, not in the program)": PICTURES,
             "sheets of pin and list pages": DATA / "paper" / "sheet", "paper calls record (gzip)": DATA / "paper" / "record.json.gz",
             "words (gzip)": DATA / "raw" / "words", "words again": DATA / "raw" / "words-again",
             "cuts (WebP)": DATA / "raw" / "cuts", "row pictures (WebP)": DATA / "raw" / "rows",
             "engine and host code": None, "setup": DATA / "setup.json"}
    out = {}
    for name, p in parts.items():
        if p is None:
            files = [f for f in SRC.rglob("*.py") if "__pycache__" not in f.parts]
        else:
            files = [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file()]
        out[name] = sum(f.stat().st_size for f in files)
    return out


def main():
    pc = build()
    s = sizes()
    print(json.dumps({k: round(v / 2 ** 20, 2) for k, v in s.items()}, indent=1))
    src = sum(v for k, v in s.items() if not k.startswith("pictures"))
    print(f"src total {src / 2 ** 20:.1f} MiB (before the Python packages); /_p {s[next(iter(s))] / 2 ** 20:.1f} MiB; "
          f"rows {len(pc)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
