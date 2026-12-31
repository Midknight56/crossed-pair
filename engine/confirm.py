"""The step "Is this your inverter?".

    find_rows(pair, list_ids)               -> the rows to confirm, found in code (free), or "none" with the pages
    answer_confirmed(client, pair, ids, ref) -> the answer for the row the person confirmed

Only after the person confirms a row does the code read that row's battery cell and notes. The model never picks a
row and never says yes alone: a yes from the code still goes through the notes check.
"""
from engine.cable import read_cable  # noqa: E402  (tests replace it here)
from engine import docs, proof, rows, notes as notes_mod
from engine.present import cable_view


def pages_to_read(doc_id, pair):
    """The pages a person should read when no row names their inverter: those that print its brand, else all."""
    texts = docs.page_texts(doc_id)
    hits = [p for p, t in sorted(texts.items()) if proof.names_brand(t, pair["inverter"]["brand"])]
    return hits or sorted(texts)


def list_meta(list_ids):
    """What the page prints about each list: its title and date (data/lists.json), and its address when that answered
    (tools/check_links.py writes data/link_ok.json)."""
    import json
    lists = json.loads((docs.ROOT / "data" / "lists.json").read_text(encoding="utf-8"))
    path = docs.ROOT / "data" / "link_ok.json"
    ok = json.loads(path.read_text(encoding="utf-8")).get("lists", {}) if path.exists() else {}
    return {lid: {"title": lists.get(lid, {}).get("title", lid), "date": lists.get(lid, {}).get("date"),
                  **({"link": ok[lid]["url"], "pdf": ok[lid]["pdf"]} if lid in ok else {})}
            for lid in list_ids}


def find_rows(pair, list_ids):
    c = rows.candidates(pair, list_ids)
    # the pages go with every reply: a "no" to the last row also ends in "not on this list"
    return {"found_by": c["found_by"], "rows": c["rows"], "lists": list(list_ids),
            "pages": {lid: pages_to_read(lid, pair) for lid in list_ids}, "meta": list_meta(list_ids),
            "brand_on": [lid for lid in list_ids if brand_printed(lid, pair)]}


def brand_printed(doc_id, pair):
    """Whether a page of this list prints the inverter's brand: "not your model" then, not "not your inverter"."""
    return any(proof.names_brand(t, pair["inverter"]["brand"]) for t in docs.page_texts(doc_id).values())


def answer_confirmed(client, pair, list_ids, ref, reader=None):
    j = rows.judge(pair, list_ids, ref)
    row = j["confirmed"]
    ev = [{"doc": j["doc"], "page": j["page"], "quote": j["row"], "checked": True, "by": "code"}]
    base = {"confirmed": {k: row[k] for k in ("ref", "printed", "typed", "kind", "picture")}, "setting": None,
            "evidence": ev, "calls": [], "lists": list(list_ids), "meta": list_meta(list_ids), "proof": {k: j.get(k) for k in
            ("kind", "doc", "page", "row", "cell", "why")}, "row_view": _row_view(pair, list_ids, ref, j)}
    if j["kind"] == "no":
        words = j["note"]["text"] if j.get("note") else f"cell {j['cell']!r}"
        out = dict(base, verdict="excluded", reason=f"the list's own row says no (code check): {j['row']} ; {words}")
        if j.get("note"):
            n = j["note"]
            out["evidence"] = ev + [{"doc": n["doc"], "page": n["page"], "quote": n["text"], "checked": True,
                                     "by": "code"}]
            out["note"] = n
        out["cable"] = dict(NO_CABLE)  # SAFETY: the maker rules the pair out, so no cable is drawn
        out["cable_view"] = cable_view(out["cable"], pair)
        return out
    if j["kind"] != "yes":
        why = j["why"][:1].upper() + j["why"][1:]
        return _with_cable(client, pair, dict(base, verdict="papers_silent",
                                              reason=f"{why}. Read page {j['page']} of this list yourself"), reader=reader)
    out = notes_mod.notes_check(client, pair, dict(base, verdict="on_list", reason="the row you confirmed names "
                                                    "this battery (code check)"))
    return _after_notes(client, pair, out, j, list_ids, reader)


NOTES_NOT_SETTLED = "We could not settle the maker's notes for this row"


def notes_to_read(doc_id):
    """The pages that hold the notes the notes question asks about: lettered notes and remarks in cells. Numbered
    lines are left out: they never go to the model, and on the BYD list they are page titles, not notes."""
    return sorted({n["page"] for n in notes_mod.collect_notes(doc_id) if not (n["mark"] and n["mark"].isdigit())})


def _after_notes(client, pair, out, j, list_ids, reader):
    """What the notes check decides, before any cable call:
    excluded: a note rules the pair out. The same as the row's own "no": no cable, and no paid cable call.
    a condition: the note as printed, with its mark and page, goes in the row's note block. The cable is drawn.
    papers_silent: the notes could not be settled. The page says so, with the notes page to read. The cable is drawn,
    as for a pair that no list names, but it is never shown as a plain yes."""
    rv = out.get("row_view")
    shown = list((rv or {}).get("notes") or [])
    if out["verdict"] == "excluded":
        n = out.get("note") or {}
        if n and n not in shown:
            shown.append(n)
        out["row_view"] = dict(rv or {}, notes=shown)
        out["reason"] = "A note of the maker's list rules this pair out (code check)"
        out["cable"] = dict(NO_CABLE)  # SAFETY: the maker rules the pair out, so no cable is drawn
        out["cable_view"] = cable_view(out["cable"], pair)
        return out
    if out["verdict"] == "on_list":
        out["setting"] = j.get("setting")
        n = out.get("condition_note")
        if out.get("condition") and n and n not in shown:
            shown.append(n)
        out["row_view"] = dict(rv or {}, notes=shown)
    elif out["verdict"] == "papers_silent":
        pages = notes_to_read(j["doc"]) if j.get("doc") else []
        names = [str(x) for x in pages]
        where = (f"page {names[0]}" if len(names) == 1 else "pages " + ", ".join(names[:-1]) + " and " + names[-1]) \
            if names else f"page {j['page']}"
        out["reason"] = f"{NOTES_NOT_SETTLED}. Read the notes on {where} of this list yourself before you buy"
    return _with_cable(client, pair, out, _link(j.get("cell")), reader=reader)


NO_LIST_TEXT = "No list we have names this pair."
NO_LIST_CAVEAT = "No maker says that these two will talk. The cable is only the first step."
NO_CABLE = {"wires_answer": "not_drawn", "wires": None, "calls": [],
            "reason": "We draw no cable for this pair. The maker says it does not fit."}


def _link(cell):
    """The link type a row prints ("CAN", "RS485"), as a hint for the cable question; else none."""
    c = str(cell or "").upper().replace(" ", "")
    return next((k for k in ("CAN", "RS485") if k in c), None)


def _with_cable(client, pair, out, link=None, reader=None):
    """reader: read_cable, or for a person's own file engine.own.reader."""
    out["cable"] = (reader or read_cable)(client, pair, link=link)
    out["calls"] = list(out.get("calls") or []) + list(out["cable"].get("calls") or [])
    out["cable_view"] = cable_view(out["cable"], pair)
    return out


def _row_view(pair, list_ids, ref, j):
    """The row picture for screen V2. A picture that cannot be cut never stops the answer: the page then shows
    the row's words only."""
    try:
        from engine.rowview import row_view
        return row_view(pair, list_ids, ref, j)
    except Exception as e:  # noqa: BLE001
        return {"error": f"row picture not cut: {type(e).__name__}"}


def answer_no_list(client, pair, list_ids, reader=None):
    """No list names the pair, or the person said no to every row: the cable question only."""
    out = {"verdict": "no_list", "text": NO_LIST_TEXT, "caveat": NO_LIST_CAVEAT, "evidence": [], "setting": None, "calls": [],
           "lists": list(list_ids), "meta": list_meta(list_ids)}
    return _with_cable(client, pair, out, reader=reader)
