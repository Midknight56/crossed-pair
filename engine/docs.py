"""The papers: makers' lists and manuals, as page text and page pictures.

The files are other people's documents. They stay in data/raw/ (git ignores them);
data/lists.json and data/manuals.json hold the links, dates and hashes.
"""
import base64
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
WORDS = RAW / "words"  # the free reader's words, made by tools/words.py

FILES = {
    # lists
    "deye-0133": "lists/deye_0133_official.pdf",
    "deye-0002": "lists/deye_0002_seller_copy.pdf",
    "pylontech-2.38": "lists/pylontech_v2.38_memodo.pdf",
    "solax-2026-11-26": "lists/solax_lv_thirdparty_letter.pdf",
    "victron-wiki": "lists/victron_battery_compat_raw.txt",
    "dyness-2026-07-15": "lists/dyness_20260715_inverterwarehouse.pdf",
    "dyness-2024-02-22": "lists/dyness_lv_compat_enertik.pdf",
    "byd-lvs-1.11": "lists/byd_lvs_mcl_v1.11_memodo.pdf",
    "byd-hvb-1.6": "lists/byd_hvb_hvm_hvs_v1.6_gpc.pdf",
    # manuals
    "deye-se-g10.2": "manuals/deye_se_g10.2_manual.pdf",
    "felicity-ivem-lv": "manuals/felicity_ivem_lv_autosolar.pdf",
    "felicity-ivem6048-ii-fr": "manuals/felicity_ivem6048ii_fr.pdf",
    "deye-sun-3-6k-sg04lp1-eu-2024": "manuals/deye_sun_3-6k_sg04lp1_eu_240813.pdf",
    "pylontech-us3000c-ul": "manuals/pylontech_us3000c_ul_manual.pdf",
    "deye-se-g5.1-pro-b": "manuals/deye_se_g5.1_pro_b_au_v01_20250917.pdf",
    "victron-ve-can-bms-cable": "manuals/victron_canbus_bms_cable_raw.txt",
    # the cable test (docs/CABLE-TEST-BAR.md)
    "victron-gx-manual": "manuals/cable-test/victron_gx_manual.pdf",
    "byd-lvs-bmu-1.2": "manuals/cable-test/byd_battery-box_premium_lv_bmu_manual_v1.2.pdf",
    "pytes-48100r-te-plus": "manuals/cable-test/pytes_48100r-te-plus_manual.pdf",
    "pytes-e-box-48100r-v1.4": "manuals/cable-test/pytes_e-box-48100r_manual.pdf",
    "weco-5k3-xp": "manuals/cable-test/weco_5k3-xp_battery_manual.pdf",
    "growatt-spf-3500-5000-es": "manuals/cable-test/growatt_spf3500-5000es_manual_v4.pdf",
    "deka-dd5300": "manuals/cable-test/deka_duration_dd5300_manual.pdf",
    "solis-s6-eh2p-lv": "manuals/cable-test/solis_s6-eh2p-lv-us_manual_v1.6.pdf",
    "discover-helios": "manuals/cable-test/discover_helios_manual_805-0090_revi.pdf",
    "solark-12k-2p-n": "manuals/cable-test/solark_12k-2p-n_installation_manual.pdf",
    "renon-xcellent-plus": "manuals/cable-test/renon_xcellent_plus_us_manual.pdf",
    "sma-sunny-island-6.0h": "manuals/cable-test/sma_sunny_island_44m-60h-80h_operating_manual.pdf",
    "uz-l051100-a": "manuals/cable-test/uz_energy_l051100-a_battery_manual.pdf",
    "luxpower-sna-3-6k": "manuals/cable-test/luxpower_sna3000-6000_wpv_manual.pdf",
    "homegrid-stackd": "manuals/cable-test/homegrid_stackd_install_manual_v1.3.pdf",
}


def doc_path(doc_id):
    return RAW / FILES[doc_id]


def is_text(doc_id):
    return FILES[doc_id].endswith(".txt")


@lru_cache(maxsize=64)
def _page_texts(doc_id):
    path = doc_path(doc_id)
    if is_text(doc_id):
        return {1: path.read_text(encoding="utf-8")}
    import pymupdf
    with pymupdf.open(path) as d:
        return {i + 1: p.get_text() for i, p in enumerate(d)}


def page_texts(doc_id):
    """{page number from 1: text}. A text-only page that is a picture gives little or no text."""
    return dict(_page_texts(doc_id))


@lru_cache(maxsize=256)
def _file_hash(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def words_path(doc_id):
    """Where tools/words.py saved the free reader's words of this manual (by the hash of its file)."""
    return WORDS / f"{_file_hash(str(doc_path(doc_id)))}.json"


@lru_cache(maxsize=64)
def _ocr_pages(path_str, mtime):
    import json
    return json.loads(Path(path_str).read_text(encoding="utf-8")).get("pages") or {}


def _ocr(doc_id):
    try:
        path = words_path(doc_id)
    except (KeyError, OSError):
        return {}
    if not path.exists():
        return {}
    return _ocr_pages(str(path), path.stat().st_mtime)


def ocr_words(doc_id, page):
    """The free reader's words of one page, in the shape of pymupdf's get_text("words"):
    (x0, y0, x1, y1, text, line, line, word number in the line). [] when the words were not made."""
    out, count = [], {}
    for text, x0, y0, x1, y1, line in _ocr(doc_id).get(str(page)) or []:
        out.append((x0, y0, x1, y1, text, line, line, count.get(line, 0)))
        count[line] = count.get(line, 0) + 1
    return out


AGAIN = RAW / "words-again"  # the free reader's second reading of a cut table (version 4)
AGAIN_DPI = 450  # the first reading draws the whole page at about 300 dpi; the second reads the cut at 450
AGAIN_MARGIN = (200, 80)  # points around the CAN labels: the pin numbers sit in the same rows or columns


def ocr_again(doc_id, page):
    """The free reader's second reading of the cut table on one page, in the shape of ocr_words. The cut is the box
    of the page's CAN labels (first reading) with a margin, drawn at AGAIN_DPI. Saved in data/raw/words-again/ by the
    file's hash; made here on Windows when missing, else [] (no second reading means no wire)."""
    import json
    import os
    try:
        path = AGAIN / f"{_file_hash(str(doc_path(doc_id)))}.json"
    except (KeyError, OSError):
        return []
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"doc": doc_id, "pages": {}}
    if str(page) not in saved["pages"]:
        if os.name != "nt":
            return []
        saved["pages"][str(page)] = _read_cut(doc_id, page)
        AGAIN.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(saved), encoding="utf-8")
    return [tuple(x) for x in saved["pages"][str(page)]]


def _read_cut(doc_id, page):
    import json
    import shutil
    import subprocess
    import tempfile
    import pymupdf
    from engine.witness import _labels
    labs = _labels(ocr_words(doc_id, page))
    if not labs:
        return []
    tmp = Path(tempfile.mkdtemp(prefix="again-"))
    try:
        with pymupdf.open(doc_path(doc_id)) as d:
            pg = d[page - 1]
            mx, my = AGAIN_MARGIN
            clip = pymupdf.Rect(min(x[1] for x in labs) - mx, min(x[2] for x in labs) - my,
                                max(x[3] for x in labs) + mx, max(x[4] for x in labs) + my) & pg.rect
            pg.get_pixmap(clip=clip, dpi=AGAIN_DPI).save(str(tmp / "p0001.png"))
        ocr = Path(__file__).resolve().parent.parent / "tools" / "ocr.ps1"
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ocr), "-In", str(tmp),
                        "-Out", str(tmp / "o.jsonl")], capture_output=True, timeout=300, check=True)
        r = json.loads((tmp / "o.jsonl").read_text(encoding="utf-8").splitlines()[0])
        s, out = 72 / AGAIN_DPI, []
        for li, line in enumerate(r["lines"]):
            for k, (t, x, y, wd, ht) in enumerate(line):
                out.append([round(clip.x0 + x * s, 1), round(clip.y0 + y * s, 1), round(clip.x0 + (x + wd) * s, 1),
                            round(clip.y0 + (y + ht) * s, 1), t, li, li, k])
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def ocr_texts(doc_id):
    return {int(p): " ".join(w[0] for w in ws) for p, ws in _ocr(doc_id).items()}


def search_texts(doc_id):
    """The text of each page for the page search: the text layer plus the free reader's words that the layer does not
    have (a word that both have counts once). A pin table that is a picture is found this way."""
    layer, ocr = page_texts(doc_id), ocr_texts(doc_id)
    out = {}
    for pg in sorted(set(layer) | set(ocr)):
        text = layer.get(pg, "")
        have = {t.lower() for t in text.split()}
        extra = []
        for t in ocr.get(pg, "").split():
            if t.lower() not in have:
                have.add(t.lower())
                extra.append(t)
        out[pg] = (text + " " + " ".join(extra)).strip() if extra else text
    return out


def page_count(doc_id):
    return len(_page_texts(doc_id))


def page_png(doc_id, page, dpi=110):
    import pymupdf
    with pymupdf.open(doc_path(doc_id)) as d:
        return d[page - 1].get_pixmap(dpi=dpi).tobytes("png")


def data_url(png_bytes):
    return "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")


MAX_TILE_ASPECT = 1.6  # height / width. A taller page is cut into tiles so the text stays big enough to read.


def page_pngs(doc_id, page, dpi=110):
    """The page as one PNG, or as several overlapping tiles from top to bottom when the page is tall."""
    import pymupdf
    with pymupdf.open(doc_path(doc_id)) as d:
        pg = d[page - 1]
        r = pg.rect
        if r.height / r.width <= MAX_TILE_ASPECT:
            return [pg.get_pixmap(dpi=dpi).tobytes("png")]
        tile_h = r.width * 1.4
        overlap = r.width * 0.08
        tiles, top = [], r.y0
        while True:
            bottom = min(top + tile_h, r.y1)
            tiles.append(pg.get_pixmap(dpi=dpi, clip=pymupdf.Rect(r.x0, top, r.x1, bottom)).tobytes("png"))
            if bottom >= r.y1:
                return tiles
            top = bottom - overlap
