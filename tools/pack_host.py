"""Pack the data the live host needs (no pymupdf there, so the pages are made on this PC). No deploy.

    python tools/pack_host.py     -> dist/host-pack/ (git ignores dist/) and docs/HOST-PACK.md

Other people's papers stay in the PRIVATE part of the program, never in the web files. What goes in, per paper the
app holds (manuals and makers' lists):
  texts.json        every page's text layer and the page search text (text layer + the free reader's words)
  words.json        the free reader's words of the packed pages (data/raw/words), for the witness and the cuts
  pages/<p>-<i>.png the page pictures the reader can send, at the reader's own 110 dpi and tiles, packed tighter
                    with the same pixels: a manual: see manual_pages; a list: every page
Shared: data/raw/words-again (second readings of cut tables), data/raw/cuts (cut pictures), and data/raw/rows of the
lists the app holds.
It writes the packed size beside the free limit, read from Cloudflare's limits page on 28 Dec 2026.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import cable, docs  # noqa: E402
from engine.pages import rank_pages  # noqa: E402

OUT = ROOT / "dist" / "host-pack"
RAW = ROOT / "data" / "raw"
FREE_LIMIT = 64 * 2 ** 20  # Workers Free "Worker size (uncompressed)": 64 MiB; "Only the uncompressed bundle size counts"
LIMIT_SOURCE = "developers.cloudflare.com/workers/platform/limits/, read 28 Dec 2026"


def held_docs():
    from tools import dev_server  # noqa: F401  (registers the practice manuals the app shows)
    from tools.first_test import lists_for
    from tools.cable_test import ROWS, pair_of
    lists = set()
    for row in ROWS.values():
        lists.update(lists_for(dict(pair_of(row), id="x")))
    return sorted(cable.COVERS), sorted(d for d in lists if d in docs.FILES)


def manual_pages(doc, kind):
    """The pages engine.cable can send: the first 4 ranked pages and the next page a table goes on to; for an
    inverter also what the wrong-port step adds: the 8 best ranked, and the page before and after a sent page that
    prints CAN-H and CAN-L (only such a page can be the wrong port). Ranked on the reader's own page text
    (engine.cable imports docs.search_texts as page_texts: the text layer plus the free reader's words)."""
    from engine.schema import text_signals
    texts = {n: t for n, t in docs.search_texts(doc).items() if n not in cable.LEAVE_OUT.get(doc, [])}
    first = cable.with_next_pages(doc, [p for p, _ in rank_pages(texts, top=cable.PAGES_PER_MANUAL)])
    if kind != "inverter":
        return sorted(first)
    ranked = [p for p, _ in rank_pages(texts, top=2 * cable.PAGES_PER_MANUAL)]
    ports = [p for p in first if {"CANH", "CANL"} <= text_signals(texts.get(p, ""))]
    return sorted(set(first) | set(ranked) | {q for p in ports for q in (p - 1, p + 1) if q in texts})


def small_png(png):
    """The same pixels, packed tighter (lossless): the model sees exactly the picture it sees on this PC."""
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(png))
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    out = buf.getvalue()
    assert Image.open(io.BytesIO(out)).tobytes() == im.tobytes()
    return out if len(out) < len(png) else png


def pack():
    if OUT.exists():
        shutil.rmtree(OUT)
    manuals, lists = held_docs()
    rows = []
    for kind, ids in (("manual", manuals), ("list", lists)):
        for doc in ids:
            d = OUT / "papers" / doc
            (d / "pages").mkdir(parents=True)
            texts = {"layer": docs.page_texts(doc), "search": docs.search_texts(doc)}
            (d / "texts.json").write_text(json.dumps(texts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            pages = ([] if docs.is_text(doc) else
                     manual_pages(doc, cable.COVERS[doc][0]) if kind == "manual" else list(range(1, docs.page_count(doc) + 1)))
            words = {p: w for p, w in docs._ocr(doc).items() if int(p) in pages}  # the search text holds the rest
            if words:
                (d / "words.json").write_text(json.dumps(words, separators=(",", ":")), encoding="utf-8")
            for p in pages:
                for i, png in enumerate(docs.page_pngs(doc, p, 110), 1):
                    (d / "pages" / f"{p}-{i}.png").write_bytes(small_png(png))
            rows.append({"doc": doc, "kind": kind, "pages": pages, "of": docs.page_count(doc),
                         "bytes": sum(f.stat().st_size for f in d.rglob("*") if f.is_file())})
    for name in ("words-again", "cuts"):
        shutil.copytree(RAW / name, OUT / name)
    for doc in lists:  # the row pictures of the lists the app holds; other lists' rows stay home
        if (RAW / "rows" / doc).exists():
            shutil.copytree(RAW / "rows" / doc, OUT / "rows" / doc)
    size = {name: sum(f.stat().st_size for f in (OUT / name).rglob("*") if f.is_file())
            for name in ("papers", "words-again", "cuts", "rows")}
    total = sum(size.values())
    (OUT / "manifest.json").write_text(json.dumps({"papers": rows, "bytes": size, "total": total}, indent=1),
                                       encoding="utf-8")
    return rows, size, total


def mib(n):
    return f"{n / 2 ** 20:.1f} MiB"


def main():
    rows, size, total = pack()
    lines = ["# What the live host gets (packed, not deployed)", "",
             "Made by `python tools/pack_host.py` into `dist/host-pack/` (git ignores it: other people's papers).",
             "", "| Part | Size |", "| --- | --- |"]
    lines += [f"| {k} | {mib(v)} |" for k, v in size.items()]
    lines += [f"| **all** | **{mib(total)}** |", "",
              f"Free limit: 64 MiB for the whole program, uncompressed ({LIMIT_SOURCE}: \"Worker size "
              f"(uncompressed)\" 64 MiB on Workers Free, \"Only the uncompressed bundle size counts\"). "
              f"The pack uses {100 * total / FREE_LIMIT:.0f}% of it. The Python engine and its packages come on top; "
              "that size is measured when the host program is built.", "",
              f"{len(rows)} papers. Pages packed as pictures, of the pages each paper has:", "",
              "| Paper | Kind | Pages packed | Of | Size |", "| --- | --- | --- | --- | --- |"]
    lines += [f"| {r['doc']} | {r['kind']} | {len(r['pages'])} | {r['of']} | {mib(r['bytes'])} |" for r in rows]
    (ROOT / "docs" / "HOST-PACK.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Packed {mib(total)} of the free 64 MiB ({100 * total / FREE_LIMIT:.0f}%). {len(rows)} papers.", size)
    return 0 if total < FREE_LIMIT else 1


if __name__ == "__main__":
    sys.exit(main())


def missing(pack=OUT):
    """What the reader would send for the app's own rows (tools/cable_test.py ROWS) that the pack lacks: its first
    pages of both manuals, as pictures, and each paper's texts. [] when the pack holds all of it."""
    from tools.cable_test import ROWS, pair_of
    out = []
    for rid, row in ROWS.items():
        pair = dict(pair_of(row), id=rid)
        for side in ("inverter", "battery"):
            for doc in cable._find_all(side, pair[side]):  # read-only use of the frozen reader's own lookup
                d = pack / "papers" / doc
                if not (d / "texts.json").exists():
                    out.append(f"{rid}: {doc} texts")
                    continue
                if docs.is_text(doc):
                    continue
                texts = {n: t for n, t in docs.search_texts(doc).items() if n not in cable.LEAVE_OUT.get(doc, [])}
                for p in cable.with_next_pages(doc, [p for p, _ in rank_pages(texts, top=cable.PAGES_PER_MANUAL)]):
                    if not (d / "pages" / f"{p}-1.png").exists():
                        out.append(f"{rid}: {doc} page {p}")
    return out
