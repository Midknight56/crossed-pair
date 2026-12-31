"""The notes check: a second, small question for every yes, with a net in code under it.

Why (25 Dec 2026, second test, P49): Pylontech Ver.2.38 page 4 prints "GW-ES/ES-C10h". The "h" is a mark.
Page 8 says "h Not Compatible with Pelio-L and UF5000". The first question quoted the row and said yes.

1. collect_notes reads every note of a list from its text layer: lettered notes ("h Not Compatible ..."),
   numbered notes ("2. The purchaser should confirm ..."), and any other line that says "not compatible"
   or "only ... compatible with" (a remark in a cell).
2. notes_check asks the model about the row as printed, all the notes and the two names: which mark is on
   the row, and does a note forbid or limit this pair. Note words it gives must be in the notes.
3. The net in code: a note that says "not compatible" and names this battery, or "Only X and Y are
   compatible with Z" where this battery is not X or Y, gives no plain yes. A note that does not name the
   inverter counts only when the row carries its mark.
"""
import re

from engine import docs
from engine.schema import parse_json, quote_on_page

NOTES_MODEL = "nvidia/Nemotron-3.5-Super-VL"
_LETTER = re.compile(r"^\s*([a-z])\s+(\S.*)$")
_NUMBER = re.compile(r"^\s*(\d{1,2})\.\s+([A-Z].*)$")
_ENDS = re.compile(r"^\s*(please note|for any inquiries)", re.I)
_RULE_WORDS = re.compile(r"not\s+compatible|\bonly\b.*\bcompatible\s+with", re.I)
_STOP = {"the", "series", "inverter", "inverters", "hybrid", "mentioned", "in", "list", "above", "and", "with",
         "type", "types", "a", "an", "of", "for", "all"}


def collect_notes(doc_id):
    """Every note of one list: [{"doc", "page", "mark", "text"}]. mark is a letter, a number or None."""
    out = []
    for p, text in sorted(docs.page_texts(doc_id).items()):
        lines = text.splitlines()
        cur = None
        used = set()
        for i, line in enumerate(lines):
            m = _LETTER.match(line) or _NUMBER.match(line)
            if m:
                cur = {"doc": doc_id, "page": p, "mark": m.group(1), "text": m.group(2).strip()}
                out.append(cur)
                used.add(i)
                continue
            if cur is not None:
                if not line.strip() or _ENDS.match(line):
                    cur = None
                    continue
                # a note goes on over the next lines: they start with a space, a "(1)" or a small letter
                if line[:1].isspace() or line.lstrip().startswith("(") or line.lstrip()[:1].islower() \
                        or not cur["text"].rstrip().endswith((".", ":")):
                    cur["text"] += " " + line.strip()
                    used.add(i)
                    continue
                cur = None
        for i, line in enumerate(lines):  # remarks in cells
            if i not in used and _RULE_WORDS.search(line):
                out.append({"doc": doc_id, "page": p, "mark": None, "text": line.strip()})
    return out


def note_pages(doc_id):
    return {n["page"] for n in collect_notes(doc_id)}


def scope_of(doc_id, page, notes=None):
    """The notes page that closes the table on this page: the first page at or after it with marked notes."""
    pages = sorted({n["page"] for n in (notes or collect_notes(doc_id)) if n["doc"] == doc_id and n["mark"]})
    return next(((doc_id, p) for p in pages if p >= page), None)


# names

def _expand_slashes(text):
    """"Force L1/L2" also reads as "Force L2"; "Force-H1/H2" also as "Force-H2". Returns the variants."""
    variants = [text]
    for tok in set(re.findall(r"\S*/\S*", text)):
        parts = tok.split("/")
        head = parts[0]
        for alt in parts[1:]:
            full = alt
            if alt and len(alt) < len(head):
                tail = re.search(r"[A-Za-z]*\d+[A-Za-z]*$", head)
                if tail:
                    full = head[:tail.start()] + alt
            variants.append(text.replace(tok, full))
        variants.append(text.replace(tok, head))
    return variants


def _words(text):
    return [w.strip(".:;,()[]'\"`").lower() for w in re.split(r"[\s\-,;()/]+", str(text)) if w.strip(".:;,()[]'\"`")]


def _has_run(words, run):
    n = len(run)
    return n > 0 and any(words[i:i + n] == run for i in range(len(words) - n + 1))


def names_battery(text, battery_model):
    run = _words(battery_model)
    return any(_has_run(_words(v), run) for v in _expand_slashes(text))


def _kw_numbers(phrase):
    """The power sizes a phrase names: "ET 15~30KW/40KW/50KW" gives [(15, 30), (40, 40), (50, 50)]."""
    out = []
    for a, b in re.findall(r"(\d+(?:\.\d+)?)\s*(?:~|-|to)\s*(\d+(?:\.\d+)?)\s*k", phrase, re.I):
        out.append((float(a), float(b)))
    rest = re.sub(r"(\d+(?:\.\d+)?)\s*(?:~|-|to)\s*(\d+(?:\.\d+)?)\s*k", " ", phrase, flags=re.I)
    out += [(float(x), float(x)) for x in re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)\s*kw", rest, re.I)]
    return out


def _model_kw(model):
    m = re.search(r"(\d+(?:\.\d+)?)\s*k", str(model), re.I)
    return float(m.group(1)) if m else None


def names_inverter(phrase, inverter):
    """True when the phrase names this inverter: its first word is the brand (or a model word) of the
    inverter, every other word without a digit is a word of the inverter's brand or model, and when the
    phrase names power sizes ("ET 15~30KW/40KW/50KW") the inverter's own size is one of them."""
    pair_words = set(_words(f"{inverter['brand']} {inverter['model']}"))
    low = f"{inverter['brand']} {inverter['model']}".lower()
    for long, short in (("sunny island", "si"), ("sunny boy storage", "sbs")):  # SMA's own short names
        if long in low:
            pair_words.add(short)
    for v in _expand_slashes(phrase):
        ws = [w for w in _words(v) if w not in _STOP]
        if not ws or ws[0] not in pair_words:
            continue
        if all(w in pair_words for w in ws if not any(ch.isdigit() for ch in w)):
            sizes, kw = _kw_numbers(phrase), _model_kw(inverter["model"])
            if sizes and kw is not None and not any(a <= kw <= b for a, b in sizes):
                return False
            return True
    return False


def _names_any_inverter(phrase):
    """True when a phrase names some inverter (it has words left after the small words)."""
    return any(w not in _STOP and not w.isdigit() for w in _words(phrase))


def row_marks(row_text, marks):
    """Note marks printed on the row: a lone letter, or a letter glued to the end of a model name
    ("GW-ES/ES-C10h", "LVM-48Pc") or a cell ("On/off-gridd")."""
    found = set()
    for tok in str(row_text).split():
        t = tok.strip(".,;:()")
        if t in marks:
            found.add(t)
        elif len(t) >= 3 and t[-1] in marks and t[-1].islower():
            base = t[:-1]
            if base[-1:].isdigit() or base[-1:].isupper() or base.lower().endswith(("grid", "series", "v")):
                found.add(t[-1])
    return found


def _same_battery(bat, name):
    """The battery is this name, or one of the family it names: "Powercube X" names X1 and X2,
    "Powercube X/H V2 series" names H2-V2. "Force-H2-V2" does not name "Force-H2"."""
    a = [w for w in _words(bat) if w not in _STOP]
    b = [w for w in _words(name) if w not in _STOP]
    if a == b:
        return True
    if len(a) != len(b):
        return False
    diff = [(x, y) for x, y in zip(a, b) if x != y]
    return len(diff) == 1 and re.fullmatch(re.escape(diff[0][1]) + r"\d+", diff[0][0]) is not None


def _sentences(text):
    return [s for s in re.split(r"(?<=[.;])\s+", text) if s.strip()]


def net(pair, notes, marks, scope=None):
    """The note that forbids this pair, or None. Code only: no model. A mark counts only for notes in scope
    (the notes under the row's own table); scope None means every note."""
    inv, bat = pair["inverter"], pair["battery"]["model"]
    for n in notes:
        applies_by_mark = n["mark"] is not None and n["mark"] in marks \
            and (scope is None or (n["doc"], n["page"]) in scope)
        for s in _sentences(n["text"]):
            # A sentence that names an inverter counts only for that inverter. The mark decides only for a
            # sentence that names none ("h Not Compatible with Pelio-L and UF5000").
            m = re.search(r"\bonly\s+(.+?)\s+(?:is|are)\s+compatible\s+with\s+(.+)", s, re.I)
            if m:
                names = [x for x in re.split(r"\s*(?:,|\band\b)\s*", m.group(1)) if x.strip()]
                if names_inverter(m.group(2), inv) \
                        and not any(_same_battery(bat, x) for nm in names for x in _expand_slashes(nm)):
                    return n
                continue
            if re.search(r"not\s+compatible", s, re.I) and names_battery(s, bat):
                mm = re.search(r"not\s+compatible\s+with", s, re.I)
                left, right = (s[:mm.start()], s[mm.end():]) if mm else (s, "")
                other = right if names_battery(left, bat) else left  # the side that is not the battery
                if names_inverter(other, inv) or (applies_by_mark and not _names_any_inverter(other)):
                    return n
    return None


NOTES_RULES = """You check one row of a battery maker's compatibility list against the notes of that list.
You get: the inverter and the battery, the row as printed, and every note of the list with its mark.
A mark is a small letter or number printed after a name or a cell, for example "C10h" carries mark "h".
Answer in JSON only:
{"row": "<the row as printed>", "row_marks": ["<each mark on the row>"],
 "effect": "none" | "forbids" | "limits" | "unclear",
 "note_mark": "<the mark of the note that decides, or null>",
 "note_words": "<that note's words, copied exactly, or null>",
 "reason": "<one short sentence>"}
"forbids": a note says this battery does not work with this inverter (for example "not compatible", or
"only X and Y are compatible" and this battery is not X or Y).
"limits": a note sets a condition for this pair (a firmware, a setting, an extra part).
"none": no note touches this pair. A note that is only for other names does not touch it.
"unclear": you cannot tell. Never guess."""


def notes_check(client, pair, answer, model=NOTES_MODEL):
    """Takes a yes from the list question. Returns it as a yes, a yes with a condition, a not compatible,
    or a refusal. Adds "calls", "note", "condition", "notes_reason"."""
    ev = [e for e in answer.get("evidence", []) if e.get("checked")]
    out = dict(answer)
    out["calls"] = list(answer.get("calls", []))
    lists = sorted({e["doc"] for e in ev})
    notes = [n for d in lists for n in collect_notes(d)]
    row = " | ".join(e["quote"] for e in ev)
    marks_all = {n["mark"] for n in notes if n["mark"]}

    # general numbered notes speak to every pair: the code shows them and the net reads them; the model
    # does not get them (replay of 25 Dec 2026: it called them conditions or "unclear", and refused 2 right yes)
    model_notes = [n for n in notes if not (n["mark"] and n["mark"].isdigit())]
    reply_json = None
    if model_notes:
        listing = "\n".join(f"[{n['mark'] or '-'}] (page {n['page']}) {n['text']}" for n in model_notes)
        user = (f"Inverter: {pair['inverter']['brand']} {pair['inverter']['model']}\n"
                f"Battery: {pair['battery']['brand']} {pair['battery']['model']}\n"
                f"Row as printed: {row}\n\nNotes of the list:\n{listing}")
        reply = client.chat(model, [{"role": "system", "content": NOTES_RULES}, {"role": "user", "content": user}])
        out["calls"].append(reply["cost"])
        reply_json = None if reply.get("cut") else parse_json(reply["text"])
    model_marks = set()
    if isinstance(reply_json, dict):
        model_marks = {str(x) for x in (reply_json.get("row_marks") or []) if str(x) in marks_all}
    marks = row_marks(row, marks_all) | model_marks

    # numbered notes ("2. The purchaser should confirm ...") speak to every pair. They never change the verdict, they
    # are not a condition, and they are not shown: in the lists we hold they are Deye's setup
    # line (the row's own setting is shown), two general lines, and BYD's page titles ("1 Minimum Configuration List").
    scope = {scope_of(e["doc"], e["page"], notes) for e in ev if e.get("page")} - {None}
    hit = net(pair, notes, marks, scope)
    if hit:
        out.update(verdict="excluded", note=hit, notes_reason="a note of the list forbids this pair (code check)")
        out["evidence"] = ev + [{"doc": hit["doc"], "page": hit["page"], "quote": hit["text"], "checked": True}]
        return out
    if not model_notes:
        out["notes_reason"] = "the list has no notes for single pairs"
        return out
    if not isinstance(reply_json, dict):
        out.update(verdict="papers_silent", notes_reason="the notes answer could not be read")
        return out
    effect = reply_json.get("effect")
    words = reply_json.get("note_words")
    all_notes = "\n".join(n["text"] for n in model_notes)
    if effect in ("forbids", "limits") and not (words and quote_on_page(words, all_notes)):
        out.update(verdict="papers_silent", notes_reason="the note words are not in the notes")
        return out
    if effect == "forbids":
        n = next((x for x in model_notes if quote_on_page(words, x["text"])), {"doc": lists[0], "page": None, "text": words})
        out.update(verdict="excluded", note=n, notes_reason=reply_json.get("reason"))
        return out
    if effect == "limits":
        n = next((x for x in model_notes if quote_on_page(words, x["text"])), None)
        out.update(condition=words, notes_reason=reply_json.get("reason"))
        if n is not None:
            out["condition_note"] = n  # the note as printed, with its mark and page: the page shows this
        return out
    if effect == "none":
        out["notes_reason"] = reply_json.get("reason")
        return out
    out.update(verdict="papers_silent", notes_reason="the notes answer was unclear")
    return out
