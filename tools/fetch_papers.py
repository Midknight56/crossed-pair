"""Fetch the makers' papers into data/raw/ (git does not hold them: they are other people's documents).

    python tools/fetch_papers.py            # download what is missing, then check every hash
    python tools/fetch_papers.py --check    # no download: say what is there and whether it matches
    python tools/fetch_papers.py --table    # print the table of address, date and hash (for the README)

Each paper's address, date and hash (the first 16 hex digits of its sha256) come from data/lists.json and
data/manuals.json. Victron's two pages are wiki pages; their raw text comes from the wiki's own export
(?do=export_raw). A web page can change after we read it: then the hash differs, the script says so, and the
tests still run on the new copy (a page that changed is a finding, not a fault of the copy).
"""
import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.docs import FILES, RAW  # noqa: E402

AGENT = "Mozilla/5.0 (compatible; paper-fetch/1.0)"


def papers():
    out = {}
    for name in ("lists.json", "manuals.json"):
        for k, v in json.loads((ROOT / "data" / name).read_text(encoding="utf-8")).items():
            if not k.startswith("_") and k in FILES:
                out[k] = v
    return out


def sha16(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def address(meta, path):
    url = meta["url"]
    return url + ("&" if "?" in url else "?") + "do=export_raw" if path.suffix == ".txt" else url


def fetch(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return len(data)


# The app cuts the Victron cable page from its printed copy (engine.present.PRINTED_COPY), so it is fetched too, from the
# wiki's own "export to PDF". Each print carries its print date, so the check reads its words without the date lines:
# the first 16 hex digits of the sha256 of those words, read on 30 Dec 2026.
PRINTED_TEXT16 = {"victron-ve-can-bms-cable": "6bc17c4955dde259"}


def printed_copies():
    """{doc: (address, path, text16)} of every printed copy the app cuts."""
    from engine.present import PRINTED_COPY
    urls = json.loads((ROOT / "data" / "manuals.json").read_text(encoding="utf-8"))
    return {k: (urls[k]["url"] + "?do=export_pdf", RAW / f, PRINTED_TEXT16[k]) for k, f in PRINTED_COPY.items()}


def printed_text16(path):
    import re
    import pymupdf
    with pymupdf.open(path) as d:
        words = "\n".join(line for pg in d for line in pg.get_text().splitlines()
                          if not re.search(r"\d{4}-\d\d-\d\d \d\d:\d\d", line))
    return hashlib.sha256(words.encode()).hexdigest()[:16]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--table", action="store_true")
    a = ap.parse_args(argv)
    meta = papers()
    if a.table:
        print("| Paper | Address | Date | sha256 (16) |\n| --- | --- | --- | --- |")
        for k, v in meta.items():
            print(f"| {k} | {v['url']} | {v.get('date') or v.get('pdf_date', '')} | {v.get('sha256_16', '')} |")
        return 0
    bad = 0
    for k, v in meta.items():
        path = RAW / FILES[k]
        if not path.exists() and not a.check:
            try:
                n = fetch(address(v, path), path)
                print(f"fetched {k}: {n} bytes")
            except Exception as e:  # a dead link is reported, never hidden
                print(f"FAILED  {k}: {e} ({v['url']})")
                bad += 1
                continue
        if not path.exists():
            print(f"missing {k}")
            bad += 1
            continue
        got, want = sha16(path), v.get("sha256_16")
        print(f"{'ok     ' if got == want else 'CHANGED'} {k}: {got}" + ("" if got == want else f" (we read {want})"))
    for k, (url, path, want) in printed_copies().items():
        if not path.exists() and not a.check:
            try:
                print(f"fetched {k} (printed copy): {fetch(url, path)} bytes")
            except Exception as e:  # a dead link is reported, never hidden
                print(f"FAILED  {k} (printed copy): {e} ({url})")
                bad += 1
                continue
        if not path.exists():
            print(f"missing {k} (printed copy)")
            bad += 1
            continue
        got = printed_text16(path)
        print(f"{'ok     ' if got == want else 'CHANGED'} {k} (printed copy, words): {got}" + ("" if got == want else f" (we read {want})"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
