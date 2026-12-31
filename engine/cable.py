"""The cable question in the live flow (step 5, 25 Dec 2026).

    manuals_for(pair) -> {"a": inverter manual id or None, "b": battery manual id or None}
    read_cable(client, pair, link=None) -> the checked pin map (engine.schema.validate_wiring) plus "calls"

It runs after the row step, and also when no list names the pair. A side with no manual we hold gets no call:
the answer is "the papers do not say", with the reason.
"""
import json
from pathlib import Path

from engine import witness
from engine.ask import read_wiring
from engine.docs import search_texts as page_texts  # text layer + free reader (job 3)
from engine.names import compact
from engine.schema import norm_signal, text_signals
from engine.pages import rank_pages

PAGES_PER_MANUAL = 4  # as in the first test
DATES = {}  # doc id -> printed date, for papers that data/manuals.json does not date
SAY_PICK_PAPER = "Look at the version or the date of your own battery."

# Which models each manual we hold covers (data/manuals.json holds the links, dates and pages). A sister model is
# never covered: Felicity's IVEM6048-II manual is not the IVEM5048-LV's.
COVERS = {
    "victron-ve-can-bms-cable": ("inverter", "victron", ["MultiPlus-II 48/5000", "MultiPlus-II 48/3000",
                                                         "MultiPlus-II 48/8000", "Quattro-II 48/5000"]),
    "deye-sun-3-6k-sg04lp1-eu-2024": ("inverter", "deye", ["SUN-3K-SG04LP1-EU", "SUN-3.6K-SG04LP1-EU",
                                                           "SUN-5K-SG04LP1-EU", "SUN-6K-SG04LP1-EU"]),
    "felicity-ivem-lv": ("inverter", "felicity", ["IVEM5048-LV", "IVEM3024-LV", "IVEM3048-LV"]),
    "felicity-ivem6048-ii-fr": ("inverter", "felicity", ["IVEM6048-II"]),
    "pylontech-us3000c-ul": ("battery", "pylontech", ["US3000C"]),
    "deye-se-g5.1-pro-b": ("battery", "deye", ["SE-G5.1 Pro-B", "SE-G5.1Pro-B"]),
    "deye-se-g10.2": ("battery", "deye", ["SE-G10.2"]),
    # the cable test (docs/CABLE-TEST-BAR.md)
    "victron-gx-manual": ("inverter", "victron", ["Cerbo GX"]),
    "growatt-spf-3500-5000-es": ("inverter", "growatt", ["SPF 5000 ES", "SPF 3500 ES"]),
    "solis-s6-eh2p-lv": ("inverter", "solis", ["S6-EH2P LV"]),
    "solark-12k-2p-n": ("inverter", "solark", ["12K-2P-N"]),
    "sma-sunny-island-6.0h": ("inverter", "sma", ["Sunny Island 6.0H", "Sunny Island 8.0H", "Sunny Island 4.4M"]),
    "luxpower-sna-3-6k": ("inverter", "luxpower", ["SNA 6000", "SNA 5000", "SNA 3000"]),
    "byd-lvs-bmu-1.2": ("battery", "byd", ["Battery-Box Premium LVS", "Battery-Box Premium LVL"]),
    "pytes-48100r-te-plus": ("battery", "pytes", ["E-BOX 48100R", "E-BOX 48100R-TE+"]),
    "pytes-e-box-48100r-v1.4": ("battery", "pytes", ["E-BOX 48100R"]),  # two papers, one name: rule B
    "weco-5k3-xp": ("battery", "weco", ["5K3 XP"]),
    "deka-dd5300": ("battery", "deka", ["Duration DD5300", "DD5300"]),
    "discover-helios": ("battery", "discover", ["HELIOS"]),
    "renon-xcellent-plus": ("battery", "renon", ["Xcellent Plus"]),
    "uz-l051100-a": ("battery", "uz", ["L051100-A"]),
    "homegrid-stackd": ("battery", "homegrid", ["Stack'd"]),
}

# Pages never sent: each holds a published cable, the key of the cable test (docs/CABLE-TEST-BAR.md, "Left out").
LEAVE_OUT = {"weco-5k3-xp": [51], "deka-dd5300": [60], "homegrid-stackd": [19]}


def _name(side):
    return f"{side['brand']} {side['model']}"


def _find_all(side_name, part):
    brand, model = compact(part["brand"]), compact(part["model"])
    return [doc for doc, (side, maker, models) in COVERS.items()
            if side == side_name and brand.startswith(maker) and model in {compact(m) for m in models}]


def _find(side_name, part):
    found = _find_all(side_name, part)
    return found[0] if found else None


def manuals_for(pair):
    return {"a": _find("inverter", pair["inverter"]), "b": _find("battery", pair["battery"])}


def _date(doc):
    if doc in DATES:
        return DATES[doc]
    path = Path(__file__).resolve().parent.parent / "data" / "manuals.json"
    meta = json.loads(path.read_text(encoding="utf-8")).get(doc, {}) if path.exists() else {}
    return meta.get("date") or meta.get("pdf_date") or "no date printed"


def _read_one(client, pair, a_doc, b_doc, link):
    pages = {s: [p for p, _ in rank_pages({n: t for n, t in page_texts(d).items() if n not in LEAVE_OUT.get(d, [])},
                                          top=PAGES_PER_MANUAL)] for s, d in (("a", a_doc), ("b", b_doc))}
    pages = {s: with_next_pages(d, pages[s]) for s, d in (("a", a_doc), ("b", b_doc))}
    out = read_wiring(client, pair, a_doc, pages["a"], b_doc, pages["b"], link=link)
    if out.get("wrong_port"):
        out = _wrong_port_again(client, pair, out, a_doc, b_doc, pages, link)
    else:
        out = _silent_needs_proof(client, pair, out, {"a": a_doc, "b": b_doc}, pages, link)
    out = witness.check(client, out)  # no wire without a second witness (engine/witness.py)
    out["manuals"] = {"a": a_doc, "b": b_doc}
    out["settings"] = [_for_pair(s, pair) for s in out.get("settings") or []]
    return out


NEXT_PAGES = 2  # at most this many next pages added for one manual
MORE_PAGES = 4  # at most this many more pages when the only CAN port found is not for the battery
SAY_WRONG_PORT = ("The CAN pins we found in this manual are for its {name} port, not for the battery. We found no pin "
                  "table of the battery port. Read it here:")
HINT_WRONG_PORT = ("Port {name} on page {page} of doc {doc} is not the inverter's battery port: it is for {name}. Find "
                   "the port the inverter uses for its battery (often named BMS, BAT or battery CAN) and give its pin "
                   "table. If these pages do not print it, say the papers do not say.")


def with_next_pages(doc, pages, texts=None):
    """Version 5 (rows G07, G13): a port table may go on to the next page (SolaX: PARALLEL on page 69, BMS on page
    70). A sent page whose words hold CAN-H and CAN-L takes its next page along when the next page holds them too."""
    texts = page_texts(doc) if texts is None else texts
    out, added = [], 0
    for p in pages:
        out.append(p)
        nxt = p + 1
        if (added < NEXT_PAGES and nxt not in pages and nxt not in out and nxt in texts
                and nxt not in LEAVE_OUT.get(doc, []) and {"CANH", "CANL"} <= text_signals(texts.get(p, ""))
                and {"CANH", "CANL"} <= text_signals(texts[nxt])):
            out.append(nxt)
            added += 1
    return out


def _wrong_port_again(client, pair, out, a_doc, b_doc, pages, link):
    """Version 5 (rows G07, G13): the only inverter port with CAN pins on the sent pages is not for the battery. Look on
    more pages: the pages beside it and the next ranked pages. Still none: not sure. Never a wire from that port."""
    wp = out["wrong_port"]
    texts = {n: t for n, t in page_texts(a_doc).items() if n not in LEAVE_OUT.get(a_doc, [])}
    ranked = [p for p, _ in rank_pages(texts, top=2 * PAGES_PER_MANUAL)]
    more = [p for p in [wp["page"] - 1, wp["page"] + 1] + ranked if p in texts and p not in pages["a"]]
    more = list(dict.fromkeys(more))[:MORE_PAGES]
    hint = HINT_WRONG_PORT.format(name=wp["name"], page=wp["page"], doc=wp["doc"])
    # the new pages right after the wrong port's page: at the 8 picture cap the lowest-ranked pages go first
    order = [wp["page"]] + more + [p for p in pages["a"] if p != wp["page"]]
    again = read_wiring(client, pair, a_doc, order, b_doc, pages["b"], link=link, hint=hint)
    again["calls"] = list(out.get("calls") or []) + list(again.get("calls") or [])
    again["asked_again"] = hint
    if again.get("a_port") and not again.get("wrong_port") and _layout(again["a_port"]):
        return again
    again.update({"wires_answer": "unsure", "wires": None, "unsure": {
        "side": "a", "doc": wp["doc"], "page": wp["page"], "port": wp["name"], "how": "wrong_port",
        "text": SAY_WRONG_PORT.format(name=wp["name"])}})
    again.pop("port_choice", None)
    return again


SAY_SILENT_PROOF = "Our reader says these papers print no pin table, but our text reader finds CAN-H and CAN-L here. Read it here:"
HINT = ("Our own text reader found the labels CAN-H and CAN-L printed on page {page} of doc {doc} (side {side}). "
        "Read that page again for side {side}'s pin table. A data plug may have more than 8 pins.")


def _printed_labels(doc, page):
    """True when the text layer or the free reader has both a CAN-H and a CAN-L label on the page."""
    try:
        both = (witness.page_words(doc, page), witness.docs.ocr_words(doc, page))
    except (IndexError, KeyError, OSError, ValueError):  # a page that cannot be read is no proof
        return False
    for words in both:
        sigs = {lab[0] for lab in witness._labels(words)}
        if {"CANH", "CANL"} <= sigs:
            return True
    return False


def silent_proof(out, docs_by_side, pages):
    """[(side, doc, page)]: each side with no port in the answer whose sent pages print both labels (first such page)."""
    found = []
    for side in ("a", "b"):
        if out.get(f"{side}_port"):
            continue
        page = next((p for p in pages[side] if _printed_labels(docs_by_side[side], p)), None)
        if page is not None:
            found.append((side, docs_by_side[side], page))
    return found


def _silent_needs_proof(client, pair, out, docs_by_side, pages, link):
    """Version 4 (rows F02, F13, F14): "the papers do not say" is taken only when our own readers find no CAN-H and
    CAN-L on the sent pages of the silent side. Else ask once more, naming the page; still silent is "not sure"."""
    if out.get("wires_answer") != "papers_silent":
        return out
    proof = silent_proof(out, docs_by_side, pages)
    if not proof:
        return out
    hint = " ".join(HINT.format(side=s, doc=d, page=p) for s, d, p in proof)
    again = read_wiring(client, pair, docs_by_side["a"], pages["a"], docs_by_side["b"], pages["b"], link=link, hint=hint)
    again["calls"] = list(out.get("calls") or []) + list(again.get("calls") or [])
    again["asked_again"] = hint
    if again.get("wires_answer") != "papers_silent":
        return again
    side, doc, page = proof[0]
    shown = [{"side": s, "doc": d, "page": p} for s, d, p in proof]
    for s in ("a", "b"):
        port = again.get(f"{s}_port") or out.get(f"{s}_port")
        if port and s not in {x["side"] for x in shown}:
            shown.append({"side": s, "doc": port["doc"], "page": port["page"]})
    again.update({"wires_answer": "unsure", "wires": None,
                  "unsure": {"side": side, "doc": doc, "page": page, "how": "silent_proof", "text": SAY_SILENT_PROOF,
                             "pages": shown}})
    return again


def _layout(port):
    if not port:
        return None
    h = [int(n) for n, lab in port["pins"].items() if norm_signal(lab) == "CANH"]
    lo = [int(n) for n, lab in port["pins"].items() if norm_signal(lab) == "CANL"]
    return (h[0], lo[0]) if len(h) == 1 and len(lo) == 1 else None


def read_cable(client, pair, link=None, paper=None):
    docs = {"a": _find_all("inverter", pair["inverter"]), "b": _find_all("battery", pair["battery"])}
    if paper:  # the person picked one of two papers (rule B)
        docs = {s: [paper] if paper in d else d for s, d in docs.items()}
    missing = [_name(pair[k]) for k, s in (("inverter", "a"), ("battery", "b")) if not docs[s]]
    if missing:
        return {"wires_answer": "papers_silent", "wires": None, "a_port": None, "b_port": None, "left_out": [],
                "calls": [], "reason": "We hold no manual for " + " or ".join(missing) + ".",
                "manuals": {s: (d[0] if d else None) for s, d in docs.items()}}
    multi = "b" if len(docs["b"]) > 1 else ("a" if len(docs["a"]) > 1 else None)
    if multi is None:
        return _read_one(client, pair, docs["a"][0], docs["b"][0], link)
    # Rule B: two papers for one model. Read each; if their CAN pins differ, ask.
    outs = [_read_one(client, pair, d if multi == "a" else docs["a"][0], d if multi == "b" else docs["b"][0], link)
            for d in docs[multi]]
    calls = [c for o in outs for c in o.get("calls") or []]
    seen = [(o["manuals"][multi], _layout(o.get(f"{multi}_port")), o) for o in outs]
    layouts = []
    for _, lay, _o in seen:
        if lay and lay not in layouts:
            layouts.append(lay)
    if len(layouts) > 1:
        return {"wires_answer": "choose_paper", "wires": None, "a_port": None, "b_port": None, "left_out": [],
                "settings": [], "calls": calls, "manuals": {multi: docs[multi]},
                "paper_outs": {d: dict(o, calls=[]) for d, lay, o in seen if lay},
                "paper_choice": {"side": multi, "say": SAY_PICK_PAPER, "papers": [
                    {"doc": d, "date": _date(d), "can_h": lay[0], "can_l": lay[1], "page": o[f"{multi}_port"]["page"]}
                    for d, lay, o in seen if lay]}}
    best = next((o for _, lay, o in seen if lay), outs[0])
    return dict(best, calls=calls)


def _names(text, part):
    t = compact(text)
    brand = compact(part["brand"].split()[0])
    return bool(t) and (compact(part["model"]) in t or (len(brand) >= 3 and brand in t))


def _for_pair(setting, pair):
    """a manual's setting is this pair's setting only when its page names the other box
    (model or brand). Else it stays as printed, with a note."""
    other, word = (pair["inverter"], "inverter") if setting.get("box") == "battery" else (pair["battery"], "battery")
    text = (page_texts(setting["doc"]) or {}).get(setting.get("page"), "") if setting.get("doc") else ""
    s = dict(setting, for_this_pair=_names(text, other))
    if not s["for_this_pair"]:
        s["note"] = f"It does not name this {word}."
    return s
