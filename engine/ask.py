"""The two questions put to the model. Both read pages as pictures, and both answers go through schema checks.

1. check_list: is this inverter and battery pair on a maker's compatibility list?
2. read_wiring: from the two manuals, which pin goes to which pin, and which menu settings?

The vision model is NVIDIA Nemotron 3.5 Super VL on Nebius Token Factory.
"""
from engine import table as table_mod, proof as proof_mod, docs
from engine.client import RequestTooLarge
from engine import notes as notes_mod
from engine.schema import parse_json, text_signals, validate_list_answer, validate_wiring

VISION_MODEL = "nvidia/Nemotron-3.5-Super-VL"
DPI = 110

# Token Factory's docs give no size limit for one request (llms-full.txt and the vision page, read 20 Dec 2026).
# The byte cap is my pick, kept well under common gateway limits. A 413 reply splits the batch again.
# The picture cap is Token Factory's own: the first live call (25 Dec 2026) got HTTP 400
# "At most 8 image(s) may be provided in one prompt. (parameter=image)".
MAX_IMAGES_PER_CALL = 8
MAX_B64_BYTES_PER_CALL = 4_000_000  # base64 picture bytes in one request; about 3 MB of PNG

LIST_RULES = """You check makers' compatibility lists for a home solar system.
You get one inverter and one battery, and the pages of the makers' lists, each marked with its doc id and page number.
Answer with exactly one verdict:
- "on_list": a list names this pair as compatible. The brand must be named, and the model must be named, or fall inside a named range or series (for example a made-up row ABC-(4.2-9)K-X1 covers ABC-6K-X1 and ABC-9K-X1, but not ABC-10K-X1 or ABC-3K-X1), or the row says all of that brand's low voltage series.
- "excluded": a list names this pair and says it is not compatible.
- "not_on_list": the lists you were given do not name this pair.
- "papers_silent": you cannot tell from these pages.
A wrong "on_list" is the worst possible answer. If you are not sure, answer "papers_silent".
Many pages also come with their text layer: the exact characters printed on the page. Read model names, numbers and ranges from the text layer, not from the picture; use the picture to see which words share a row.
For "on_list" and "excluded", copy the words of the row exactly as they are printed on that page, from its text layer when it has one.
Reply with one JSON object only:
{"verdict": "...", "evidence": [{"doc": "doc id", "page": 1, "quote": "exact words from that page"}], "setting": "setup number the list gives, or null", "link": "CAN or RS485 if the list says, or null", "reason": "one short sentence"}"""

WIRING_RULES = """You read two equipment manuals and work out the data cable between an inverter (side a) and a battery (side b).
Data cable and settings only. Never give mains or battery power wiring.
You get pages from each manual as pictures, each marked with its doc id and page number. Pin tables are often pictures: read them.
Rules:
- Copy each pin label exactly as printed. Number pins as each maker numbers them.
- A port table counts only if the page is from the manual of that exact model. If a side's pin table is not in its own pages, set that port to null and say so in notes.
- A wire joins the same signal on both sides (CAN-H to CAN-H, CAN-L to CAN-L, RS485 A to A, B to B). Never guess a pin.
- If the link type is given, map only that link.
- must_not: pins a manual says to leave empty, or pins that a straight 8 wire cable would join wrongly.
- settings: menu or switch settings the manuals name for battery communication, each with its page.
- A data plug may be an RJ45 plug or a bigger plug (for example a 16 pin COM plug). Every such pin table counts.
- List EVERY pin table on the pages that has CAN-H and CAN-L (or the link type's pins), one entry per port: a manual may print two ports. Give each port its printed name and its printed use (for example "communicate with the inverter", "for parallel use"). Never merge two tables into one. If one port has two layouts (a switch position, a version), give each layout its own entry, and in "tell_apart" copy exactly the paper's own printed words that tell this layout from the other (a colour, a switch, a version, a model); give "" if the paper prints no such words.
- If either pin table is missing, wires_answer is "papers_silent" and wires is null. A refusal is better than a wrong map.
Reply with one JSON object only:
{"a_ports": [{"doc": "...", "page": 1, "name": "port name as printed", "use": "printed use, or empty", "tell_apart": "", "pins": {"1": "label", "2": "label"}}],
 "b_ports": [...],
 "wires_answer": "map" or "papers_silent",
 "wires": [{"signal": "CAN-H", "a_pin": 4, "b_pin": 4}] or null,
 "must_not": [{"side": "a" or "b", "pins": [1], "why": "...", "doc": "...", "page": 1}],
 "settings": [{"box": "inverter" or "battery", "setting": "...", "doc": "...", "page": 1}],
 "notes": "one or two short sentences"}"""


def _page_unit(doc_id, p, all_text):
    """One page as message parts: its label, then its picture or pictures (or its text for a web page)."""
    if docs.is_text(doc_id):
        parts = [{"type": "text", "text": f"[doc {doc_id}, page {p}, web page text]\n{all_text.get(p, '')[:20000]}"}]
        return {"key": (doc_id, p), "parts": parts, "images": 0, "bytes": len(parts[0]["text"])}
    tiles = docs.page_pngs(doc_id, p, DPI)
    parts = []
    layer = (all_text.get(p) or "").strip()
    if layer:  # the exact characters; small range numbers are misread from the picture (P02, 25 Dec 2026)
        parts.append({"type": "text", "text": f"[doc {doc_id}, page {p}, text layer]\n{layer}"})
    for i, png in enumerate(tiles, 1):
        label = f"[doc {doc_id}, page {p}]" if len(tiles) == 1 else f"[doc {doc_id}, page {p}, part {i} of {len(tiles)}, top to bottom]"
        parts.append({"type": "text", "text": label})
        parts.append({"type": "image_url", "image_url": {"url": docs.data_url(png)}})
    return {"key": (doc_id, p), "parts": parts, "images": len(tiles),
            "bytes": sum(len(x["image_url"]["url"]) for x in parts if x["type"] == "image_url")}


def _page_parts(doc_id, pages):
    parts, texts = [], {}
    all_text = docs.page_texts(doc_id)
    for p in pages:
        texts[(doc_id, p)] = all_text.get(p, "")
        parts += _page_unit(doc_id, p, all_text)["parts"]
    return parts, texts


def pack_batches(units, max_images=MAX_IMAGES_PER_CALL, max_bytes=MAX_B64_BYTES_PER_CALL):
    """Units in order, into batches under both caps. A unit over a cap alone gets its own batch."""
    batches, cur, n, b = [], [], 0, 0
    for u in units:
        if cur and (n + u["images"] > max_images or b + u["bytes"] > max_bytes):
            batches.append(cur)
            cur, n, b = [], 0, 0
        cur.append(u)
        n += u["images"]
        b += u["bytes"]
        if n > max_images or b > max_bytes:  # an oversize unit stands alone
            batches.append(cur)
            cur, n, b = [], 0, 0
    if cur:
        batches.append(cur)
    return batches


def merge_verdicts(outs):
    """Join the answers for the parts of one question. A named "not compatible" wins, then a checked yes.
    "Not on the list" needs every part to say so; anything else is a refusal."""
    for want in ("excluded", "on_list"):
        hits = [o for o in outs if o["verdict"] == want]
        if hits:
            out = dict(hits[0])
            out["evidence"] = [e for h in hits for e in h.get("evidence", [])]
            break
    else:
        if outs and all(o["verdict"] == "not_on_list" for o in outs):
            out = dict(outs[0])
        else:
            out = {"verdict": "papers_silent", "evidence": [], "setting": None, "link": None,
                   "reason": "the parts did not agree, or a part could not be read"}
    out["downgraded"] = [d for o in outs for d in o.get("downgraded", [])]
    return out


_GENERIC = {"energy", "solar", "power", "technology", "storage", "series", "inverter", "hybrid", "battery",
            "systems", "system", "electric", "new", "co", "ltd", "inc", "ag", "gmbh", "group"}


def _inverter_words(inv):
    """The inverter's brand (first word) and its model words that are rare enough to find it by."""
    brand = notes_mod._words(inv["brand"])[:1]
    model = [w for w in notes_mod._words(inv["model"])
             if w not in _GENERIC and len(w) >= 3 and (any(c.isdigit() for c in w) or len(w) >= 5)]
    return set(brand + model)


def pages_to_send(doc_id, pair):
    """Pages of one list that go to the model. A page goes when its text layer names the inverter's brand
    (or a rare model word) or the battery, when it holds notes, or when it has no text layer.
    inverter_pages counts the pages that name the inverter: 0 is the code's own proof of "not on the list"."""
    texts = docs.page_texts(doc_id)
    n = docs.page_count(doc_id)
    if docs.is_text(doc_id):
        return {"pages": list(range(1, n + 1)), "inverter_pages": None, "battery_pages": None, "all_text": True}
    inv = _inverter_words(pair["inverter"])
    brand = set(notes_mod._words(pair["inverter"]["brand"])[:1])
    words = {p: set(notes_mod._words(texts.get(p) or "")) for p in range(1, n + 1)}
    text_pages = [p for p in words if (texts.get(p) or "").strip()]
    if text_pages and all(brand & words[p] for p in text_pages):
        inv = inv - brand  # the maker's own list prints its brand on every page: the brand picks nothing out
    keep, inv_pages, bat_pages, all_text = [], 0, 0, True
    npages = notes_mod.note_pages(doc_id)
    for p in range(1, n + 1):
        t = (texts.get(p) or "").strip()
        if not t:
            all_text = False
            keep.append(p)
            continue
        has_inv = bool(inv & words[p])
        has_bat = notes_mod.names_battery(t, pair["battery"]["model"])
        inv_pages += bool((inv | brand) & words[p])  # the proof counts the brand too
        bat_pages += has_bat
        if has_inv or has_bat:
            keep.append(p)
    # a notes page with no table goes only with a page of its own table (P51 got page 8, the 48V notes);
    # the page with the column names goes with a page that continues its table (P80 lost page 1)
    table_pages = {t["page"] for t in table_mod.tables_of(doc_id)}
    keep = [p for p in keep if p not in npages or p in table_pages or not (texts.get(p) or "").strip()]
    sp = proof_mod.spec(doc_id) or {}
    extra = set()
    for p in keep:
        h = (sp.get("header_pages") or {}).get(str(p))
        if h:
            extra.add(int(h))
        sc = notes_mod.scope_of(doc_id, p)
        if sc:
            extra.add(sc[1])
    keep = sorted(set(keep) | extra)
    return {"pages": keep, "inverter_pages": inv_pages, "battery_pages": bat_pages, "all_text": all_text}


def _name(side):
    return f"{side['brand']} {side['model']}"


def apply_proof(out, pr):
    """The gate: the AI alone can never say yes; the code alone can say no.
    The setting shown comes only from the code: a setting column or a note, as printed."""
    out = dict(out)
    out["proof"] = {k: pr.get(k) for k in ("kind", "doc", "page", "row", "cell", "why")}
    out["setting"] = None
    cut = any("cut" in d for d in out.get("downgraded", []))
    if pr["kind"] == "no":
        words = pr["note"]["text"] if pr.get("note") else f"cell {pr['cell']!r}"
        out.update(verdict="excluded",
                   reason=f"the list's own row says no (code check): {pr['row']} ; {words}"
                          + (" (the reader's reply was cut at the length cap)" if cut else ""))
        out["evidence"] = [{"doc": pr["doc"], "page": pr["page"], "quote": pr["row"], "checked": True, "by": "code"}]
        if pr.get("note"):
            n = pr["note"]
            out["evidence"].append({"doc": n["doc"], "page": n["page"], "quote": n["text"], "checked": True, "by": "code"})
            out["note"] = n
        out.pop("condition", None)
        return out
    if out["verdict"] == "on_list":
        if pr["kind"] == "yes":
            out["setting"] = pr.get("setting")
            return out
        page = next((e.get("page") for e in out.get("evidence", []) if e.get("page")), None)
        out.update(verdict="papers_silent",
                   reason=f"no proof in code: the reader said yes, but no row of the list names this inverter "
                          f"with this battery's own cell. Read page {page} yourself")
        out.pop("condition", None)
        return out
    if out["verdict"] == "papers_silent":
        if cut:
            out["reason"] = "the reader's reply was cut at the length cap"
        elif any("quote" in d or "not on page" in d for d in out.get("downgraded", [])):
            out["reason"] = "the reader's quote is not on the page"
    return out


THINK_OFF = {"chat_template_kwargs": {"enable_thinking": False}}


def check_list(client, pair, list_ids, model=VISION_MODEL, thinking="auto"):
    """thinking "auto" (part B, 25 Dec 2026): ask with thinking off; ask again with thinking on only when the
    quick answer is a refusal, or a "no" where the code holds a proof of yes. Measured on 14 pairs of the third
    test: 14 right, $0.0758, 65.6 s (thinking on alone: 13 right, $0.1460, 255.1 s)."""
    head = f"Inverter: {_name(pair['inverter'])}\nBattery: {_name(pair['battery'])}"
    units, outs, sent = [], [], {}
    for lid in list_ids:
        all_text = docs.page_texts(lid)
        pick = pages_to_send(lid, pair)
        sent[lid] = pick
        if pick["inverter_pages"] == 0 and pick["all_text"]:
            # the code's own proof: the inverter is on 0 pages of this list, so no model call for it
            outs.append({"verdict": "not_on_list", "evidence": [], "downgraded": [], "setting": None, "link": None,
                         "reason": f"the inverter's name is on 0 of {docs.page_count(lid)} pages of {lid} (code check)"})
            continue
        for p in pick["pages"]:
            u = _page_unit(lid, p, all_text)
            u["text"] = all_text.get(p, "")
            units.append(u)
    batches = pack_batches(units)
    calls, raws = [], []

    base = list(outs)

    def ask(batch, label, extra=None):
        content = [{"type": "text", "text": f"{head}\n{label}"}] + [x for u in batch for x in u["parts"]]
        messages = [{"role": "system", "content": LIST_RULES}, {"role": "user", "content": content}]
        try:
            reply = client.chat(model, messages, extra=extra)
        except RequestTooLarge:
            if len(batch) > 1:
                half = len(batch) // 2
                ask(batch[:half], label + " (first half)", extra)
                ask(batch[half:], label + " (second half)", extra)
            else:
                outs.append({"verdict": "papers_silent", "evidence": [],
                             "downgraded": [f"page {batch[0]['key']} too large for one request"]})
            return
        calls.append(reply["cost"])
        raws.append(reply["text"][:2000])
        o = validate_list_answer(parse_json(reply["text"]), {u["key"]: u["text"] for u in batch})
        if reply.get("cut"):
            o.setdefault("downgraded", []).append("reply cut at the output cap")
            o["verdict"] = "papers_silent"  # a cut reply is never trusted
        outs.append(o)

    def read(extra):
        outs[:] = list(base)
        for i, batch in enumerate(batches, 1):
            note = "" if len(batches) == 1 else (f"This message holds part {i} of {len(batches)} of the pages. "
                                                 "A pair named on another part is not your concern: judge only these pages.")
            ask(batch, note, extra)
        return merge_verdicts(outs)

    pr = proof_mod.prove(pair, list_ids)
    if thinking == "auto" and batches:
        out = read(THINK_OFF)
        if out["verdict"] == "papers_silent" or (out["verdict"] != "on_list" and pr["kind"] == "yes"):
            first = out["verdict"]
            out = read(None)
            out["asked_again"] = f"thinking on, after thinking off said {first}"
    else:
        out = read(THINK_OFF if thinking == "off" else None)
    if out["verdict"] == "on_list" and pr["kind"] == "yes":  # a yes with a proof still gets the notes check (P49)
        out = notes_mod.notes_check(client, pair, out, model=model)
        calls.extend(out.pop("calls", []))
    out = apply_proof(out, pr)
    out["calls"] = calls
    out["pages_sent"] = {k: v["pages"] for k, v in sent.items()}
    out["raw_text"] = "\n---\n".join(raws)[:8000]
    out["lists"] = list(list_ids)
    out["batches"] = len(batches)
    out["pictures"] = sum(u["images"] for u in units)
    return out


def pin_page(doc, pages):
    """The first sent page whose words hold CAN-H and CAN-L (text layer or free reader); else the first page."""
    texts = docs.search_texts(doc) or {}
    return next((p for p in pages if {"CANH", "CANL"} <= text_signals(texts.get(p, ""))), (list(pages) or [1])[0])


def read_wiring(client, pair, a_doc, a_pages, b_doc, b_pages, link=None, model=VISION_MODEL, hint=None):
    out = _read_wiring(client, pair, a_doc, a_pages, b_doc, b_pages, link, model, hint)
    if out.get("unsure", {}).get("how") != "runaway" or len(a_pages) + len(b_pages) <= 2:
        return out
    # Version 5 (row G14): a reply that ran on twice gets one more ask with fewer pages, only the page with the pins
    # of each side. Runs on again: not sure.
    pa, pb = [pin_page(a_doc, a_pages)], [pin_page(b_doc, b_pages)]
    again = _read_wiring(client, pair, a_doc, pa, b_doc, pb, link, model, hint, tries=1)
    again["calls"] = list(out["calls"]) + list(again["calls"])
    again["asked_again"] = f"fewer pages after a reply that ran on: {a_doc} {pa}, {b_doc} {pb}"
    return again


def _read_wiring(client, pair, a_doc, a_pages, b_doc, b_pages, link, model, hint, tries=2):
    head = (f"Side a, inverter: {_name(pair['inverter'])}\nSide b, battery: {_name(pair['battery'])}\n"
            f"Link type from the maker's list: {link or 'not given'}")
    a_pages, b_pages = list(a_pages), list(b_pages)
    while True:
        # Token Factory takes at most 8 pictures in one prompt (HTTP 400, live practice 28 Dec 2026). The lowest-ranked
        # page of the side with more pages is left out first.
        a_parts, a_texts = _page_parts(a_doc, a_pages)
        b_parts, b_texts = _page_parts(b_doc, b_pages)
        n = sum(1 for c in a_parts + b_parts if c.get("type") == "image_url")
        if n <= MAX_IMAGES_PER_CALL or len(a_pages) + len(b_pages) <= 2:
            break
        longer = a_pages if len(a_pages) >= len(b_pages) and len(a_pages) > 1 else b_pages
        longer.pop()
    content = [{"type": "text", "text": head},
               {"type": "text", "text": f"Pages from side a's manual (doc {a_doc}):"}] + a_parts + \
              [{"type": "text", "text": f"Pages from side b's manual (doc {b_doc}):"}] + b_parts
    if hint:  # version 4: our own readers found the labels on a page of a side the model called silent
        content.append({"type": "text", "text": hint})
    messages = [{"role": "system", "content": WIRING_RULES}, {"role": "user", "content": content}]
    reply = client.chat(model, messages)
    costs = [reply["cost"]]
    if reply.get("cut") and tries > 1:
        # Row C6: a reply that runs to the token limit gets one more try, shorter and a little freer.
        reply = client.chat(model, messages, max_tokens=8000, temperature=0.2)
        costs.append(reply["cost"])
    out = validate_wiring(parse_json(reply["text"]), {**a_texts, **b_texts})
    if reply.get("cut"):
        out.setdefault("downgraded", []).append(f"reply cut at the output cap ({tries} tries)")
        out.update({"wires_answer": "unsure", "wires": None, "unsure": {  # a cut reply is never trusted
            "side": "a", "doc": a_doc, "page": (list(a_pages) or [1])[0], "how": "runaway",
            "text": "Our reader did not finish its answer. Read the two manuals here:"}})
    out["calls"] = costs
    out["raw_text"] = reply["text"][:4000]
    out["pages_sent"] = {a_doc: list(a_pages), b_doc: list(b_pages)}
    return out
