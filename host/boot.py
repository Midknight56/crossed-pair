"""The host's start: pymupdf answered from the record, the engine's lists as on the PC (host/entry.py imports this;
tools/host_local.py imports it in plain Python on the PC, to run the host's own code there)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data"

import replay_pymupdf  # noqa: E402

sys.modules["pymupdf"] = replay_pymupdf
replay_pymupdf.load(DATA / "paper" / "record.json.gz", HERE.parent / "public" / "_p")  # the host reads them by binding
SETUP = json.loads((DATA / "setup.json").read_text(encoding="utf-8"))

from engine import cable, docs, present  # noqa: E402

docs.FILES.update(SETUP["FILES"])
cable.COVERS.clear()
cable.COVERS.update({k: (v[0], v[1], list(v[2])) for k, v in SETUP["COVERS"].items()})
cable.LEAVE_OUT.update({k: [int(x) for x in v] for k, v in SETUP["LEAVE_OUT"].items()})
docs._file_hash = lambda path: SETUP["HASHES"][Path(str(path)).name]  # the PDF is not here; its hash came along
_WORDS = {}


def _ocr(doc_id):
    """The free reader's words, from the packed file (gzip) that tools/build_host.py wrote; as engine/docs.py _ocr."""
    import gzip
    if doc_id not in _WORDS:
        name = SETUP["HASHES"].get(Path(docs.FILES.get(doc_id, "")).name)
        f = DATA / "raw" / "words" / f"{name}.json.gz"
        _WORDS[doc_id] = (json.loads(gzip.decompress(f.read_bytes())).get("pages") or {}) if name and f.is_file() else {}
    return _WORDS[doc_id]


docs._ocr = _ocr

_pin_cut, _cut_info = present.pin_cut, present.cut_info
PACKED_CUTS = DATA / "raw" / "cuts"  # cuts made on the PC (WebP under their .png names)
MADE_CUTS = Path("/tmp/cuts")  # cuts the host makes itself from a page's sheet, for an answer the PC never saw


def _pin_cut_host(doc, page, labels, every_hit=False, cells=None):
    """The PC's cut when the pack holds it; else the host makes it from the page's sheet (the same code, the same
    name); a page with no sheet gives no picture, so the page shows the typed table, never a wrong picture."""
    if not doc or not page or docs.is_text(doc):
        return None
    if str(doc).startswith("own-"):  # a person's file: engine/own.py cuts it in its own folder and keeps nothing
        return _pin_cut(doc, page, labels, every_hit, cells=cells)
    name = present.cut_name(doc, page, labels, every_hit, cells)
    if (PACKED_CUTS / name).is_file():
        return "/cuts/" + name
    present.CUTS = MADE_CUTS
    try:
        return _pin_cut(doc, page, labels, every_hit, cells=cells)
    except replay_pymupdf.NotPacked:
        return None
    finally:
        present.CUTS = PACKED_CUTS


def _cut_info_host(path):
    if not path:
        return None
    for folder in (PACKED_CUTS, MADE_CUTS):
        side = folder / (Path(path).stem + ".json")
        if side.is_file():
            return json.loads(side.read_text(encoding="utf-8"))
    return None


present.pin_cut, present.cut_info = _pin_cut_host, _cut_info_host

from engine import rowview  # noqa: E402

_row_cut = rowview._cut


def _row_cut_host(doc, page, heads, row, cols, stem):
    """A row of a list: the PC's cut when packed; else cut here from the list page's sheet (tools/cut_rows.py)."""
    packed = (PACKED_CUTS / f"{stem}.png").is_file() and (PACKED_CUTS / f"{stem}.json").is_file()
    rowview.CUTS = PACKED_CUTS if packed else MADE_CUTS
    try:
        return _row_cut(doc, page, heads, row, cols, stem)
    finally:
        rowview.CUTS = PACKED_CUTS


rowview._cut = _row_cut_host

from engine import own  # noqa: E402  (a person's own file: wraps the calls above)

own.install()
