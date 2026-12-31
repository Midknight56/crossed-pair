"""Words for every page of every manual, read by Windows' own text reader (OCR), local, $0.

    python tools/words.py                     # every manual we hold (data/manuals.json, the practice papers)
    python tools/words.py --rows <file.json>  # also the manuals of a rows file
    python tools/words.py --doc <doc id>      # one manual

Each page is drawn at about 300 dpi (at most 2,500 px wide) and read by tools/ocr.ps1, three copies at once. The words
are saved with their place in points of the page in data/raw/words/<sha256 of the file, 16>.json (git ignores data/raw).
A manual whose file did not change is not read again. Text pages (.txt) have no picture and are skipped.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import docs  # noqa: E402

OCR = ROOT / "tools" / "ocr.ps1"
DPI, MAX_PX, COPIES = 300, 2500, 3


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def words_file(doc):
    return docs.WORDS / f"{file_hash(docs.doc_path(doc))}.json"


def read_doc(doc):
    """Read one manual; returns the number of pages read (0 when its words are already saved)."""
    if docs.is_text(doc) or not docs.doc_path(doc).exists():
        return 0
    out = words_file(doc)
    if out.exists():
        return 0
    import pymupdf
    tmp = Path(tempfile.mkdtemp(prefix="words-"))
    scale = {}
    try:
        with pymupdf.open(docs.doc_path(doc)) as d:
            for i, pg in enumerate(d):
                dpi = min(DPI, MAX_PX * 72 / pg.rect.width)
                pg.get_pixmap(dpi=round(dpi)).save(str(tmp / f"p{i + 1:04d}.png"))
                scale[i + 1] = 72 / round(dpi)
        procs = [subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(OCR),
                                   "-In", str(tmp), "-Out", str(tmp / f"part{k}.jsonl"), "-Part", str(k), "-Of", str(COPIES)],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) for k in range(COPIES)]
        for p in procs:
            _, err = p.communicate(timeout=3600)
            if p.returncode:
                raise RuntimeError(f"ocr.ps1 failed for {doc}: {err.decode(errors='replace')[:300]}")
        pages = {}
        for k in range(COPIES):
            for line in (tmp / f"part{k}.jsonl").read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                page, s = int(r["file"][1:]), scale[int(r["file"][1:])]
                words = []
                for li, ws in enumerate(r["lines"]):
                    for text, x, y, w, h in ws:
                        words.append([text, round(x * s, 1), round(y * s, 1), round((x + w) * s, 1), round((y + h) * s, 1), li])
                pages[str(page)] = words
        docs.WORDS.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"doc": doc, "pages": pages}), encoding="utf-8")
        return len(pages)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows")
    ap.add_argument("--doc")
    a = ap.parse_args()
    from tools.practice_ports import register
    register()
    if a.rows:
        from tools.cable_test import load_rows
        load_rows(a.rows)
    ids = [a.doc] if a.doc else list(docs.FILES)
    total = 0
    for doc in ids:
        n = read_doc(doc)
        total += n
        print(doc, n, "pages read" if n else "(saved already, a text page, or no file)", flush=True)
    print("DONE", total, "pages")


if __name__ == "__main__":
    main()
