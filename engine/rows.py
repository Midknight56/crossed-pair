"""Find the rows that may be the person's inverter, compare the names, and read a confirmed row (part E,
25 Dec 2026).

    candidates(pair, list_ids) -> {"found_by": "code" | "near" | "none", "rows": [...]}
    judge(pair, list_ids, ref)  -> the code's answer (kind yes / no / none) for the row the person confirmed

found_by "code": rows that name the inverter by the strict rules of engine.proof. "near": no strict row, but
rows of the same brand whose name is close (free, no model call). "none": no row; the app says "We did not find
your inverter on this list." and names the pages to read, with no model call (the model
proposing rows, was dropped on 25 Dec 2026). A row whose number differs (name_diff "other_model")
is shown but can never be confirmed, so it never gives a yes.
"""
import difflib
import re

from engine import proof
from engine.names import compact, name_diff
from engine.table import tables_of

MAX_ROWS = 3
NEAR_RATIO = 0.72  # how close a printed name must be to the typed one to be shown as a near row (my pick)


def _picture(doc_id, ref):
    if ref.get("title"):
        return f"rows/{doc_id}/p{ref['page']}-title-l{ref.get('line', 0)}.png"
    part = f"c{ref['col']}" if "col" in ref else f"r{ref['row']}"
    return f"rows/{doc_id}/p{ref['page']}-t{ref['table']}-{part}.png"


HEAD_WORDS = ("inverter", "compatible", "brand", "model", "type", "manufacturer")


def head_rows(t):
    """The rows that name the columns, without a title row that spans the whole table. Lists that print no
    "Inverter Brand" head (BYD) get their leading rows that hold a head word, at most 3."""
    rows = t["rows"]
    flagged = [i for i, r in enumerate(rows) if proof._is_header(r)]
    if flagged:
        return flagged
    out = []
    for i, r in enumerate(rows[:4]):
        cells = [" ".join(c.split()) for c in r["cells"]]
        has_word = any(w in " ".join(cells).lower() for w in HEAD_WORDS)
        if len({c for c in cells if c}) <= 1 and len(cells) > 2 and not has_word:
            continue  # a title over every column
        if not has_word:
            break
        if out:  # a second head row shares a merged cell with the first (BYD); a data row does not (Solax)
            first = [" ".join(c.split()) for c in rows[out[0]]["cells"]]
            if not any(a and a == b for a, b in zip(cells, first)):
                break
        out.append(i)
    return out[:3] or [0]


def title_lines(title):
    """The lines of a title, as the cut pictures number them (engine.rows and tools/cut_all_rows.py)."""
    return [" ".join(x.split()) for x in title.splitlines() if x.strip()]


def _picture_phone(doc_id, ref, sp):
    """On a phone a wide row prints small: the model cell alone, with the column names as text."""
    if "row" in ref and not sp.get("model_anywhere"):
        return _picture(doc_id, ref).replace(".png", "-cell.png")
    return _picture(doc_id, ref)


def _columns(t, ref, sp):
    """The names of the columns of the row, as our own text (the cut picture shows the row alone)."""
    rows = t["rows"]
    heads = [rows[i] for i in head_rows(t)]
    if "col" in ref:
        return [" ".join(h["cells"][ref["col"]].split()) for h in heads if ref["col"] < len(h["cells"])]
    bcol, mcol = sp.get("inverter_cols", (0, 1))
    out = []
    for j in (bcol, mcol):
        name = " ".join(" ".join(h["cells"][j].split()) for h in heads[:1] if j < len(h["cells"]))
        if name and name not in out:
            out.append(name)
    return out


def _best_entry(cell, inv, marks=""):
    """The printed entry of a cell that is closest to the typed model, with its match strength."""
    best, score = None, (-1, -1.0)
    for e in proof.entries(cell, marks):
        s = (proof.model_matches(e, inv), difflib.SequenceMatcher(None, compact(e), compact(inv["model"])).ratio())
        if s > score:
            best, score = e, s
    return best, score


def _item(cell, entry, marks=""):
    """The printed piece of a cell that holds the matched entry, as the list prints it ("SUN-3/3.6/5/6K-SG04LP1-EU"
    for "SUN-6K-SG04LP1-EU"), with no lead in such as "All the Low voltage inverter series:"."""
    for line in re.split(r"[\n；;，,、]", str(cell)):
        for seg in re.split(r"\s+-\s+(?=[A-Za-z])", line):
            seg = " ".join(seg.split()).strip(" *")
            if seg and compact(entry) in {compact(e) for e in proof.entries(seg, marks)}:
                return " ".join(seg.rsplit(":", 1)[-1].split())
    return " ".join(str(entry).split())


def list_name(doc_id):
    """A short name for a list: whose list it is and what it names ("Deye's list of inverters")."""
    import json
    meta = json.loads(proof.LISTS.read_text(encoding="utf-8")).get(doc_id, {})
    maker = meta.get("maker") or doc_id
    return f"{maker}'s list of {'inverters' if (meta.get('proof') or {}).get('shape') in OWN_BATTERY_SHAPES else 'batteries'}"


def _row(pair, doc_id, t, k, ref, cell, entry, strength, sp):
    typed = pair["inverter"]["model"]
    printed = entry if strength >= 2 else " ".join(cell.split())
    d = name_diff(printed, typed)
    if strength == 1:  # a brand row: the person decides; no letters are marked, the names are not alike at all
        d = dict(d, kind="words", why="the list names the brand, not the model", printed_marks=[], typed_marks=[])
    return {"ref": dict(ref, doc=doc_id, table=k), "doc": doc_id, "page": t["page"],
            "row": " | ".join(" ".join(c.split()) for c in (t["rows"][ref["row"]]["cells"] if "row" in ref else [cell])),
            "printed": printed, "label": "prints" if compact(printed) in compact(cell) else "means",
            "cell": " ".join(cell.split()), "item": _item(cell, printed, sp.get("glued_marks", "")),
            "list_name": list_name(doc_id),
            "typed": typed, "kind": d["kind"], "why": d["why"], "printed_marks": d["printed_marks"],
            "typed_marks": d["typed_marks"], "can_confirm": d["kind"] != "other_model", "strength": strength,
            "picture": _picture(doc_id, dict(ref, table=k)), "picture_phone": _picture_phone(doc_id, dict(ref, table=k), sp),
            "head_in_picture": "row" in ref and not sp.get("model_anywhere"), "columns": _columns(t, ref, sp)}


def _scan(pair, doc_id, near=False):
    """Rows of one list that name the inverter (strict), or that come close to its name (near)."""
    sp = proof.spec(doc_id)
    if not sp:
        return []
    inv = pair["inverter"]
    shape = sp["shape"]
    pages = set(sp.get("pages") or [])
    marks = sp.get("glued_marks", "")
    out = []
    if shape == "battery_rows":  # the title names the inverters: the title is the row to confirm
        title = proof._title_text(doc_id, sp)
        if proof.names_brand(inv["brand"], sp.get("inverter_brand", inv["brand"])):
            entry, (strength, ratio) = _best_entry(title, inv, marks)
            if strength or (near and ratio >= NEAR_RATIO):
                t = next(t for t in tables_of(doc_id) if not pages or t["page"] in pages)
                lines = title_lines(title)
                line = max(range(len(lines)), key=lambda q: _best_entry(lines[q], inv, marks)[1]) if lines else 0
                ref = {"page": t["page"], "title": True, "line": line}
                r = _row(pair, doc_id, t, 0, ref, lines[line] if lines else title, entry,
                         max(strength + 1, 2) if strength else 2, sp)
                r["ratio"] = ratio
                out.append(r)
        return out
    for k, t in enumerate(tables_of(doc_id)):
        if pages and t["page"] not in pages:
            continue
        rows = t["rows"]
        if shape == "inverter_columns":
            hb, ht = sp["brand_row"], sp["type_row"]
            if len(rows) <= max(hb, ht):
                continue
            for j in range(len(rows[0]["cells"])):
                if not any(proof.names_brand(rows[q]["cells"][j], inv["brand"]) for q in range(hb, ht)):
                    continue
                cell = rows[ht]["cells"][j]
                entry, (strength, ratio) = _best_entry(cell, inv, marks)
                if strength or (near and ratio >= NEAR_RATIO):
                    r = _row(pair, doc_id, t, k, {"page": t["page"], "col": j}, cell, entry,
                             (strength + 1) if strength else 2, sp)
                    r["ratio"] = ratio
                    out.append(r)
            continue
        bcol, mcol = sp["inverter_cols"]
        for i, row in enumerate(rows):
            cells = row["cells"]
            if proof._is_header(row):
                continue
            pool = [c for c in cells if c.strip()] if sp.get("model_anywhere") else (
                [cells[mcol]] if mcol < len(cells) and cells[mcol].strip() else [])
            if not pool:
                continue
            # the cell that names the model best (BYD prints the model in any column)
            cell = max(pool, key=lambda c: (proof.names_model(c, inv, marks), _best_entry(c, inv, marks)[1]))
            strength = proof.names_model(cell, inv, marks)
            entry, (_, ratio) = _best_entry(cell, inv, marks)
            if not strength and not (near and ratio >= NEAR_RATIO):
                continue
            if strength == 1 and "low voltage" in cell.lower() and not proof.low_voltage_named(inv):
                continue
            if sp.get("brand_on_page"):
                if not proof.names_brand(" ".join(w[4] for w in t["words"]), inv["brand"]):
                    continue
            elif not proof._brand_near(t, i, [bcol], inv["brand"]):
                continue
            r = _row(pair, doc_id, t, k, {"page": t["page"], "row": i}, cell, entry, strength or 2, sp)
            r["ratio"] = ratio
            out.append(r)
    return out


def _dedupe(rows):
    seen, out = set(), []
    for r in rows:
        key = (r["doc"], r["page"], compact(r["row"]))
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


# The list shapes whose batteries are all made by the list's own maker (data/lists.json "maker"). The one other
# shape, battery_rows (Deye's list of other brands' batteries for its inverters), names batteries of any brand.
OWN_BATTERY_SHAPES = {"title_battery", "battery_cell", "battery_header_cells", "inverter_columns", "battery_header_words"}


def battery_maker(doc_id):
    """The maker of every battery a list can name, or None when the list names batteries of many brands."""
    sp = proof.spec(doc_id)
    if not sp or sp.get("shape") not in OWN_BATTERY_SHAPES:
        return None
    import json
    return json.loads(proof.LISTS.read_text(encoding="utf-8")).get(doc_id, {}).get("maker")


def battery_can_be_on(pair, doc_id):
    """False when the list names only its own maker's batteries and the typed battery is of another brand: no row of
    it can name this battery, so no row of it can say yes or no for this pair."""
    maker = battery_maker(doc_id)
    return maker is None or proof.names_brand(pair["battery"]["brand"], maker) or proof.names_brand(maker, pair["battery"]["brand"])


def names_battery(pair, list_ids, row):
    """True when the code reads a yes or a no for the typed battery in this row (free, no model call)."""
    if not row["can_confirm"]:
        return False
    force = {k: v for k, v in row["ref"].items() if k != "doc"}
    return any(f["kind"] in ("yes", "no") for f in proof._prove_one(pair, row["ref"]["doc"], force=force))


def candidates(pair, list_ids):
    """The rows to offer: strict rows first, else near rows, else none. Never a model call. A list of another maker's
    batteries is not searched (battery_can_be_on). Rows whose battery cell names the typed battery come first."""
    ids = [lid for lid in list_ids if battery_can_be_on(pair, lid)]
    strict = [r for lid in ids for r in _scan(pair, lid)]
    if strict:
        top = max(r["strength"] for r in strict)
        rows = sorted((r for r in strict if r["strength"] == top), key=lambda r: -r["ratio"])
        rows = sorted(_dedupe(rows), key=lambda r: not names_battery(pair, ids, r))  # stable: the old order within
        return {"found_by": "code", "rows": rows[:MAX_ROWS]}
    near = sorted((r for lid in ids for r in _scan(pair, lid, near=True)), key=lambda r: -r["ratio"])
    if near:
        return {"found_by": "near", "rows": _dedupe(near)[:MAX_ROWS]}
    return {"found_by": "none", "rows": []}


def find_ref(pair, list_ids, ref):
    """The offered row for a ref, or None: a ref is only good when it is one of the rows offered for this pair."""
    for r in candidates(pair, list_ids)["rows"]:
        if r["ref"] == ref:
            return r
    return None


def judge(pair, list_ids, ref, offered=None):
    """The code's answer for the row the person confirmed: its battery cell and its notes. offered: the rows given
    to the person (the server keeps them); without it they are found again here, at no cost."""
    if ref.get("doc") not in list_ids:
        raise ValueError("this row is not on a list of this pair")
    rows = offered if offered is not None else candidates(pair, list_ids)["rows"]
    row = next((r for r in rows if r["ref"] == ref), None)
    if row is None:
        raise ValueError("this row was not offered for this pair")
    if not row["can_confirm"]:
        raise ValueError("a number differs: this row is another model and cannot be confirmed")
    force = {k: v for k, v in ref.items() if k != "doc"}
    found = proof._prove_one(pair, ref["doc"], force=force)
    for kind in ("no", "yes"):
        hits = [f for f in found if f["kind"] == kind]
        if hits:
            return dict(hits[0], confirmed=row)
    return {"kind": "none", "doc": ref["doc"], "page": ref["page"], "row": row["row"], "cell": None, "setting": None,
            "note": None, "confirmed": row,
            "why": "this row does not name your battery (code check)"}
