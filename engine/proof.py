"""The proof in code: the AI alone can never say yes; the code alone can say no.

prove(pair, list_ids) reads the lists' own tables (engine/table.py) and returns one of:
  yes:  a row names the inverter, the battery's OWN cell in that row holds a value that is not a "no" sign,
        and no note of the list forbids the pair;
  no:   a row names the inverter and the battery's own cell is a "no" sign, or a note forbids the pair;
  none: no such row was found (the app then says "cannot tell, read page N").
How each list is laid out comes from data/lists.json, key "proof" (one of five shapes, written by hand from
the pages).
"""
import json
import re
from functools import lru_cache

from engine import docs, notes as notes_mod
from engine.table import tables_of

LISTS = docs.ROOT / "data" / "lists.json"
NO_SIGNS_DEFAULT = {"/", "n/a", "na", "-", "x", "×", "✗", "no", ""}

# words that stand for others in the lists (SMA prints "SBS" and "SI" for its own long names)
ALIASES = [(r"sunny\s+boy\s+storage", "sbs"), (r"sunny\s+island", "si"), (r"sunny\s+tripower", "stp"),
           (r"\bsunsynk-", "sun-")]  # Sunsynk sells Deye's "SUN-..." models as "SUNSYNK-..."
# letters a brand puts before its model numbers, which its partners' lists leave out
BRAND_EXTRA = {"goodwe": {"gw"}, "deye": {"sun"}, "sunsynk": {"sun"}}
UNITS = {"k", "kw", "w", "va", "kva", "v", "kwh"}
STOPS = {"series", "serie", "via", "the", "all", "model", "models", "inverter", "inverters", "hybrid", "and", "or",
         "for", "in", "with"}


@lru_cache(maxsize=None)
def spec(doc_id):
    return json.loads(LISTS.read_text(encoding="utf-8")).get(doc_id, {}).get("proof")


def compact(s):
    return re.sub(r"[^a-z0-9.]", "", str(s).lower()).replace(".", "")


# --- names of models -------------------------------------------------------------------------------------

_TOK = re.compile(r"(?P<range>\d+(?:\.\d+)?\s*(?:kw|k)?\s*(?:~|to)\s*\d+(?:\.\d+)?"
                  r"|\d+(?:\.\d+)?\s*(?:kw|k)\s*-\s*\d+(?:\.\d+)?(?=\s*(?:kw|k))"
                  r"|\d+(?:\.\d+)?\s*-\s*\d+(?:\.\d+)?)"
                  r"|(?P<set>\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)+)"
                  r"|(?P<num>\d+(?:\.\d+)?)|(?P<word>[a-z]+)")


def _items(text):
    """A model name as words and numbers. A range "15-30" or "(3-10)" and a set "3.6/5/6" stay one item."""
    s = str(text).lower()
    for a, b in ALIASES:
        s = re.sub(a, b, s)
    s = re.sub(r"\(\d\)", " ", s)  # a footnote number such as "(1)"
    words, nums = [], []
    for m in _TOK.finditer(s):
        if m.group("word"):
            words.append(m.group("word"))
        elif m.group("num"):
            nums.append(("n", float(m.group("num"))))
        elif m.group("set"):
            nums.append(("s", frozenset(float(x) for x in m.group("set").split("/"))))
        else:
            a, b = re.split(r"\s*(?:kw|k)?\s*(?:~|-|to)\s*", m.group("range"))
            nums.append(("r", (float(a), float(b))))
    return words, nums


def _num_ok(entry, n):
    kind, v = entry
    vals = list(n[1]) if n[0] == "s" else [n[1]] if n[0] == "n" else []
    if not vals:
        return n == entry
    def one(x):
        if kind == "n":
            return x == v or x / 1000 == v  # "SPF 6K" is "SPF 6000"
        if kind == "s":
            return x in v
        return any(v[0] <= y <= v[1] for y in (x, x / 1000))  # "SPF 3K~5K" covers "SPF 5000"
    if n[0] == "s":  # a model printed as "48/5000" (volts / watts) holds the entry's number
        return any(one(x) for x in vals)
    return all(one(x) for x in vals)


def model_matches(entry, inverter):
    """2 when one printed entry ("ET 15-30", "S6-EH3P(3-10)K-H-EU", "SPF 5000 ES") names this inverter, 1 when
    only a series entry ("HYD series") does, else 0. Strict on purpose: a near name ("SPF 5000 ES Plus" against
    "SPF 5000 ES") is not the row. A list may leave off the model's last code ("SUN-12K-SG01HP3-EU-AM2")."""
    model = inverter["model"]
    best = _match_one(entry, model, inverter["brand"])
    cut = model
    for _ in range(2):
        m = re.match(r"^(.*\S)-[A-Za-z0-9]+$", cut)
        if not (m and "-" in m.group(1)):
            break
        cut = m.group(1)
        # a model cut down takes no second loosening: the cut name must be the whole entry, letter for letter
        best = max(best, _match_one(entry, cut, inverter["brand"], cut=True))
    return best


REGIONS = {"eu", "au", "uk", "us", "za"}  # a sales region code at the end of a printed name ("SUN-5K-SG04LP1-EU")


def _match_one(entry, model, brand, cut=False):
    """cut: the model's last codes were cut off. Then no second loosening: no series row, no brand code left
    out, no extra size number, no region code; only a printed range may still hold the model's size."""
    if compact(model) and compact(model) == compact(entry):
        return 2
    ew, en = _items(entry)
    iw, inn = _items(model)
    series = "series" in ew or "serie" in ew
    ew = {w for w in ew if w not in STOPS and w not in UNITS}
    iw = {w for w in iw if w not in STOPS and w not in UNITS}
    if not ew:
        return 0
    extra = BRAND_EXTRA.get(compact(brand.split()[0]), set())
    if not (ew - extra) and not en:
        return 0  # "SUN" alone is the brand's own code, not a model
    if cut and series:
        return 0
    region = set() if cut else {w for w in ew - iw if w in REGIONS and ew - iw <= REGIONS}
    if not ew - region <= iw:
        return 0
    if not series and not (iw - (set() if cut else extra)) <= ew:
        return 0
    # numbers: the entry's numbers in order; the inverter may add trailing ones (its size: "PLENTICORE G3 10")
    i = 0
    for e in en:
        while i < len(inn) and not _num_ok(e, inn[i]):
            if not series:
                return 0
            i += 1
        if i >= len(inn):
            return 0
        i += 1
    if cut and i < len(inn):
        return 0  # the cut model has size numbers the entry does not print
    return 1 if series else 2


def _slash_names(line):
    """A slash name as whole names, or None when the line has no slash. Each piece takes the head's leading code
    and the last piece's tail; a bare number takes the last piece's unit: "SUN-3/3.6/5/6K-SG04LP1-EU" gives
    SUN-3K-SG04LP1-EU ... SUN-6K-SG04LP1-EU and never the loose piece "SUN-3" (sealed rows, 25 Dec 2026)."""
    parts = [x.strip() for x in re.split(r"\s*/\s*", line) if x.strip()]
    if len(parts) < 2:
        return None
    m = re.match(r"^(.*?[^\s-])(\s*-\s*.*)$", parts[-1])
    # the tail starts at the last piece's first dash, unless that piece starts with a word ("TSOL-H" is a name)
    if m and (not re.match(r"^[A-Za-z]{2,}", m.group(1)) or re.match(r"^[A-Za-z]*\d", m.group(1))):
        core_last, tail = m.group(1), m.group(2)
    elif re.match(r"^\S+\s+\S", parts[-1]):
        # "Multiplus/Quattro 48V Series", "SPH/SPA 3K~10K TL": the words after the first are the tail
        core_last, tail = re.match(r"^(\S+)(\s+.*)$", parts[-1]).groups()
    else:
        core_last, tail = parts[-1], ""
    head = parts[0]
    letters = re.match(r"^[A-Za-z]{2,}", head)
    if letters and all(re.match(r"^" + re.escape(letters.group(0)) + r"\s*[\dA-Za-z]", x, re.I) for x in parts[1:]) \
            and re.search(r"\d", head) and all(re.search(r"\d", x) for x in parts[1:]):
        # each piece is a whole name of its own: "XTH6000-48/ XTH8000-48", "SPF 5000 ES / SPF 6000 ES PLUS"
        dash = re.search(r"-\d+[A-Za-z]*$", parts[-1])
        return [x + dash.group(0) if dash and x is not parts[-1] and not x.endswith(dash.group(0)) else x
                for x in parts]
    cores = parts[1:-1] + [core_last]
    unit = re.match(r"^\d+(?:\.\d+)?([A-Za-z]+)$", core_last)
    t = re.search(r"[A-Za-z]*\d+(?:\.\d+)?[A-Za-z]*$", head) if cores and re.match(r"^[A-Za-z]", cores[0]) \
        else re.search(r"\d+(?:\.\d+)?[A-Za-z]*$", head)
    if t:
        prefix, head_core = head[:t.start()], head[t.start():]
    elif "-" in head:
        prefix, head_core = head[:head.rfind("-") + 1], head[head.rfind("-") + 1:]
    else:
        prefix, head_core = "", head
    out = []
    for c in [head_core] + cores:
        if unit and re.fullmatch(r"\d+(?:\.\d+)?", c):
            c += unit.group(1)
        out.append(prefix + c + tail)
    return out


def entries(cell, marks=""):
    """A printed model cell as entries: one a line, split at "；", ", " and at " - " between names. A slash
    name gives only whole names (_slash_names)."""
    out = []
    cell = str(cell)
    seps = r"[\n；;，,、]"
    lines = re.split(seps, cell)
    if "\n" in cell:  # a name can wrap onto a second line ("SPF 3K~5K" / "ES")
        lines += re.split(r"[；;，,、]", cell.replace("\n", " "))
    if marks:  # a mark letter printed on the name: "Sierra 25 (380Vdc)d", "M2000H/3000H/5000H - 48c"
        lines = [re.sub(r"(?<=[0-9A-Z)])[" + marks + r"](?=\s*(?:\(\d\))?\s*$)", "", x.strip()) for x in lines]
    for line in lines:
        for seg in re.split(r"\s+-\s+(?=[A-Za-z])", line):
            seg = seg.strip(" *")
            if not seg:
                continue
            names = _slash_names(seg)
            out.append(seg)
            if names:
                out += [n.strip(" *") for n in names if n.strip(" *")]
    return out


def names_model(cell, inverter, marks=""):
    """3 for a model entry, 2 for a series entry, 1 for a brand-level row, 0 for none."""
    cell = str(cell)
    low = cell.lower()
    best = max((model_matches(e, inverter) for e in entries(cell, marks)), default=0)
    if best:
        return best + 1
    if "all" in low and ("series" in low or "models" in low):  # "All the Low voltage inverter series"
        return 1
    return 0


# a brand as other makers print it (Deye's list prints "PYLON")
BRAND_ALIASES = {"pylontech": ["pylon"], "luxpower": ["lux"], "sunsynk": ["deye"], "voltronic": ["axpert"]}


def names_brand(text, brand):
    b = compact(brand.split()[0])
    if not b:
        return False
    for c in [b] + BRAND_ALIASES.get(b, []):
        for w in re.split(r"[^a-z0-9]+", str(text).lower()):
            if w.startswith(c) and len(w) - len(c) <= 1:  # "Goodwee", "SMAb": a mark letter sits on the name
                return True
    return compact(text).startswith(compact(brand))


# --- names of batteries ----------------------------------------------------------------------------------

def battery_items(cell):
    """Every battery name a cell prints. "Force H1/H2-V2" gives "Force H1-V2" and "Force H2-V2";
    "Force-L1/L2" gives "Force-L1" and "Force-L2"; "SE-G5.1 PRO/AI-W5.1" gives both whole names."""
    text = str(cell)
    out = set()
    for piece in re.split(r"[\n，,；;\\]", text):  # whole names split at "/" (Deye, Dyness lists)
        parts = [p.strip() for p in piece.split("/") if p.strip()]
        out.update(parts)
    toks = text.replace("\n", " ").split()
    for i, t in enumerate(toks):
        prefix = toks[i - 1] if i and re.fullmatch(r"[A-Za-z]+", toks[i - 1]) else ""
        suffix = ""
        m = re.match(r"^(.*?)(-V\d+)$", t)
        if m and "/" in m.group(1):
            t, suffix = m.group(1), m.group(2)
        parts = t.split("/")
        head = parts[0]
        names = [head]
        for alt in parts[1:]:
            full = alt
            if alt and len(alt) < len(head):
                tail = re.search(r"[A-Za-z]*\d+[A-Za-z]*$", head)
                if tail:
                    full = head[:tail.start()] + alt
            names.append(full)
        for n in names:
            if not n:
                continue
            out.add(n + suffix)
            if prefix:
                out.add(f"{prefix} {n}{suffix}")
    return out


def cell_names_battery(cell, battery_model, battery_brand=""):
    want = {compact(battery_model), compact(f"{battery_brand} {battery_model}")}
    return any(compact(x) in want for x in battery_items(cell))


# --- the proof -------------------------------------------------------------------------------------------

def _no_signs(sp):
    return {s.lower() for s in sp.get("no_signs", [])} or NO_SIGNS_DEFAULT


def _row_text(row):
    return " | ".join(c.replace("\n", " ") for c in row["cells"] if c)


def _brand_near(table, idx, cols, brand):
    """The brand of a row: its own brand cell, or the nearest brand printed above or below in the same column
    (a merged cell prints the brand once, in the middle of its rows)."""
    rows = table["rows"]
    for c in cols:
        own = rows[idx]["cells"][c] if c < len(rows[idx]["cells"]) else ""
        if own.strip():
            return names_brand(own, brand)
        for step in (-1, 1):
            j = idx + step
            while 0 <= j < len(rows):
                t = rows[j]["cells"][c] if c < len(rows[j]["cells"]) else ""
                if t.strip():
                    if names_brand(t, brand):
                        return True
                    break
                j += step
    return False


def _note_hit(pair, doc_id, page, row_text):
    ns = notes_mod.collect_notes(doc_id)
    marks_all = {n["mark"] for n in ns if n["mark"]}
    marks = notes_mod.row_marks(row_text, marks_all)
    scope = {notes_mod.scope_of(doc_id, page, ns)} - {None}
    return notes_mod.net(pair, ns, marks, scope)


def _title_text(doc_id, sp):
    t = "\n".join(docs.page_texts(doc_id).get(p, "") for p in sp.get("title_pages", [1]))
    m = re.search(sp["title_pattern"], t, re.S) if sp.get("title_pattern") else None
    return m.group(1) if m else t


def _setting(sp, table, row):
    for col, name in (sp.get("setting_cols") or {}).items():
        v = row["cells"][int(col)].strip() if int(col) < len(row["cells"]) else ""
        if v:
            return f"{name}: {v}"
    return None


def _header_words(doc_id, page, token):
    """The x centres of the column names that equal token, on this page above its first data row, or on the
    page that holds the table's column names (carried over by x position)."""
    sp = spec(doc_id)
    hp = (sp.get("header_pages") or {}).get(str(page), page)
    ts = [t for t in tables_of(doc_id) if t["page"] == hp]
    if not ts:
        return []
    words = ts[0]["words"]
    first = min((r["y0"] for t in ts for r in t["rows"] if any(re.match(r"^\d", c) for c in r["cells"][1:])),
                default=1e9)
    return sorted({round((w[0] + w[2]) / 2, 1) for w in words if w[4].strip() == token and w[3] <= first + 1})


def _value_at(table, row, x, width=18):
    ws = [w for w in table["words"]
          if row["y0"] - 1 <= (w[1] + w[3]) / 2 <= row["y1"] + 1 and abs((w[0] + w[2]) / 2 - x) <= width]
    if not ws:
        return ""
    w = min(ws, key=lambda w: abs((w[0] + w[2]) / 2 - x))
    return w[4].strip()


def _found(kind, doc_id, table, row, cell="", setting=None, note=None, why="", strength=3):
    return {"kind": kind, "doc": doc_id, "page": table["page"], "row": _row_text(row), "cell": cell,
            "setting": setting if kind == "yes" else None, "note": note, "why": why, "strength": strength}


def _prove_one(pair, doc_id, force=None):
    """force: a row the person confirmed as theirs ({"page", "table", "row"}, a column {"col"} or the title
    {"title": True}). Then the inverter's name is not matched again: only the battery's own cell and the notes
    of that row are read (part E, 25 Dec 2026)."""
    sp = spec(doc_id)
    if not sp:
        return []
    inv, bat = pair["inverter"], pair["battery"]
    shape = sp["shape"]
    nos = _no_signs(sp)
    pages = set(sp.get("pages") or [])
    out = []

    if shape == "battery_rows" and not force:  # Deye 0133: the title names the inverters, each row a battery
        title = _title_text(doc_id, sp)
        if not (names_brand(inv["brand"], sp.get("inverter_brand", inv["brand"])) and names_model(title, inv)):
            return []
    if shape == "title_battery":  # Deye 0002, SolaX, BYD LVS: the title names the batteries
        title = _title_text(doc_id, sp)
        if not (cell_names_battery(title, bat["model"], bat["brand"])
                or set(notes_mod._words(bat["model"])) <= set(notes_mod._words(title))
                and len(notes_mod._words(bat["model"])) >= 3):
            return []

    seen = 0  # the most exact row that names the inverter, whether or not it names the battery
    for k, t in enumerate(tables_of(doc_id)):
        if pages and t["page"] not in pages:
            continue
        if force and (k != force.get("table") and not force.get("title")):
            continue
        rows = t["rows"]
        if shape == "inverter_columns":  # Dyness 2024: each column an inverter, each row a battery
            hb, ht = sp["brand_row"], sp["type_row"]
            if len(rows) <= max(hb, ht):
                continue
            cols = [force["col"]] if force else [
                j for j in range(len(rows[0]["cells"]))
                if any(names_brand(rows[q]["cells"][j], inv["brand"]) for q in range(hb, ht))
                and names_model(rows[ht]["cells"][j], inv)]
            for j in cols:
                for r in rows[ht + 1:]:
                    if cell_names_battery(r["cells"][sp["battery_col"]], bat["model"], bat["brand"]):
                        v = r["cells"][j].strip()
                        out.append(_found("no" if v.lower() in nos else "yes", doc_id, t, r, v,
                                          why=f"column {rows[ht]['cells'][j]!r}"))
            continue
        for i, r in enumerate(rows):
            cells = r["cells"]
            if force and shape != "battery_rows" and i != force.get("row"):
                continue
            if shape == "battery_rows":
                bc, mc = sp["battery_cols"]
                if not (names_brand(cells[bc], bat["brand"]) and cell_names_battery(cells[mc], bat["model"], bat["brand"])):
                    continue
                v = cells[sp["value_col"]].strip() if sp.get("value_col") is not None else "named"
                out.append(_found("no" if v.lower() in nos else "yes", doc_id, t, r, v, _setting(sp, t, r)))
                continue
            bcol, mcol = sp["inverter_cols"]
            model_cells = [cells[mcol]] if mcol < len(cells) else []
            if sp.get("model_anywhere"):
                model_cells = cells
            if force:
                strength = 3
            else:
                strength = max((names_model(c, inv, sp.get("glued_marks", "")) for c in model_cells if c.strip()),
                               default=0)
                if not strength:
                    continue
                if strength == 1 and "low voltage" in " ".join(model_cells).lower() and not low_voltage_named(inv):
                    continue  # "All the Low voltage inverter series" covers only a model our papers show is low voltage
                if sp.get("brand_on_page"):  # BYD prints the brand beside the table, once for many rows
                    if not names_brand(" ".join(w[4] for w in t["words"]), inv["brand"]):
                        continue
                elif not _brand_near(t, i, [bcol], inv["brand"]):
                    continue
            seen = max(seen, strength)
            if shape == "battery_cell":  # Pylontech: a cell lists the batteries of the row
                bcell = cells[sp["battery_col"]] or _carried_battery_cell(doc_id, t, i, sp)
                if not cell_names_battery(bcell, bat["model"], bat["brand"]):
                    continue
                v = "named"
            elif shape == "battery_header_cells":  # Dyness 2026: one column for each battery
                head = rows[sp["header_row"]]["cells"] if t is not None else []
                js = [j for j, h in enumerate(head) if compact(h) in {compact(bat["model"]), compact(bat["brand"] + bat["model"])}]
                if not js:
                    continue
                v = cells[js[0]].strip()
            elif shape == "battery_header_words":  # BYD HVB: column names by x position, some on page 1 only
                fam = next((tok for key, tok in sp["families"].items() if key in bat["model"].upper()), None)
                if not fam:
                    continue
                xs = _header_words(doc_id, t["page"], fam)
                vals = [_value_at(t, r, x) for x in xs]
                vals = [v for v in vals if v]
                if not vals:
                    continue
                v = next((x for x in vals if x.lower() in nos), vals[0])
            elif shape in ("title_battery", "battery_rows"):
                vs = [cells[j].strip() for j in sp.get("value_cols", []) if j < len(cells)]
                if vs and all(x.lower() in nos for x in vs):
                    out.append(_found("no", doc_id, t, r, " ".join(vs), strength=strength))
                    continue
                v = next((x for x in vs if x.lower() not in nos), "named")
            else:
                continue
            if v.lower() in nos:
                out.append(_found("no", doc_id, t, r, v, why="the battery's own cell is a 'no' sign", strength=strength))
                continue
            hit = _note_hit(pair, doc_id, t["page"], _row_text(r))
            if hit:
                out.append(_found("no", doc_id, t, r, v, note=hit, why="a note of the list forbids this pair", strength=strength))
                continue
            out.append(_found("yes", doc_id, t, r, v, _setting(sp, t, r), strength=strength))
    # the most exact row wins: a model row beats a series row ("HYD 10000/15000/20000 TL-3PH" beats "HYD series"),
    # and a series row beats a brand-level row
    # (the model row of "HYD 10000 TL-3PH" names other batteries: then the "HYD series" row proves nothing)
    top = max([seen] + [f["strength"] for f in out])
    return [f for f in out if f["strength"] == top]


def _carried_battery_cell(doc_id, table, idx, sp):
    """A merged battery cell is printed once, on one page. Rows of the same table on the next or the last page
    show an empty cell. An empty run that touches the top (bottom) of a page takes the battery cell printed last
    on the page before (first on the page after), within the same table group of the list."""
    col = sp["battery_col"]
    group = next((g for g in sp.get("groups", []) if table["page"] in g), None)
    if not group:
        return ""
    rows = table["rows"]
    data = [k for k, r in enumerate(rows) if not _is_header(r)]
    if not data:
        return ""
    run_up = all(not rows[k]["cells"][col].strip() for k in data if k <= idx)
    run_down = all(not rows[k]["cells"][col].strip() for k in data if k >= idx)
    pages = {t["page"]: t for t in tables_of(doc_id)}
    if run_up and table["page"] - 1 in group and table["page"] - 1 in pages:
        prev = [r["cells"][col] for r in pages[table["page"] - 1]["rows"] if not _is_header(r) and r["cells"][col].strip()]
        if prev:
            return prev[-1]
    if run_down and table["page"] + 1 in group and table["page"] + 1 in pages:
        nxt = [r["cells"][col] for r in pages[table["page"] + 1]["rows"] if not _is_header(r) and r["cells"][col].strip()]
        if nxt:
            return nxt[0]
    return ""


def _is_header(row):
    return any(c.replace("\n", " ").strip().lower() in ("inverter brand", "inverter type", "battery") for c in row["cells"])


def low_voltage_named(inv):
    """True when the inverter's name shows a battery side of 60 V or less ("48V", "48/5000", "-48", "LV"), or a
    model row on a low voltage page of our own papers names it (Pylontech 48V pages, Dyness LV lists, BYD LVS)."""
    m = str(inv["model"])
    if re.search(r"(?<![\d.])(12|24|48|51)\s*v\b|(?<![\d.])48\s*/|-48\b|\blv\b|-lv", m, re.I):
        return True
    for lid, pages in LOW_VOLTAGE_PAGES.items():
        sp = spec(lid)
        if not sp or not docs.doc_path(lid).exists():
            continue
        for t in tables_of(lid):
            if t["page"] not in pages:
                continue
            rows = t["rows"]
            if sp["shape"] == "inverter_columns":
                ht = sp["type_row"]
                if len(rows) > ht and any(names_model(c, inv) == 3 for c in rows[ht]["cells"]):
                    return True
                continue
            mcol = sp.get("inverter_cols", [0, 1])[1]
            for i, r in enumerate(rows):
                if mcol < len(r["cells"]) and names_model(r["cells"][mcol], inv, sp.get("glued_marks", "")) == 3 \
                        and _brand_near(t, i, [sp["inverter_cols"][0]], inv["brand"]):
                    return True
    return False


LOW_VOLTAGE_PAGES = {"pylontech-2.38": {4, 5, 6, 7}, "dyness-2026-07-15": {1}, "byd-lvs-1.11": set(range(1, 9)),
                     "dyness-2024-02-22": set(range(1, 21))}


def prove(pair, list_ids):
    """The code's own answer for a pair: kind yes, no or none, with the list, page, row and cell as proof."""
    found = [f for lid in list_ids for f in _prove_one(pair, lid)]
    for kind in ("no", "yes"):
        hits = [f for f in found if f["kind"] == kind]
        if hits:
            return dict(hits[0], all=hits)
    return {"kind": "none", "doc": None, "page": None, "row": None, "cell": None, "setting": None, "note": None,
            "why": "no row of the list names this inverter with this battery (code check)", "all": []}
