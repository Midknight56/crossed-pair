"""Strict answer shapes. A wrong yes is the worst answer, so every doubtful claim becomes a refusal.

The model's reply is never trusted as it comes. These checks run on it first:
- a list "yes" (on_list) or "excluded" needs a quote that is really on the page it names;
- a cable map needs both pin tables, each on a page that was sent, and every wire must join
  the same signal on pins that exist in those tables;
- a setting with no page is dropped.
Any failed check turns the claim into "papers_silent" and says why in "downgraded".
"""
import json
import re

VERDICTS = ("on_list", "not_on_list", "excluded", "papers_silent")
NEEDS_QUOTE = ("on_list", "excluded")


def parse_json(text):
    """The first JSON object in a model reply, or None. Drops <think> blocks and code fences."""
    if not isinstance(text, str):
        return None
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"```(?:json)?", "", text)
    start = text.find("{")
    while start != -1:
        depth = 0
        in_str = False
        esc = False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            elif ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(text[start:i + 1])
                        if isinstance(obj, dict):
                            return obj
                    except json.JSONDecodeError:
                        pass
                    break
        start = text.find("{", start + 1)
    return None


def _tokens(s):
    return re.findall(r"[a-z0-9]+", str(s).lower())


_PART_SPLIT = re.compile(r"[\s/;,|\uff1b\uff0c]+")  # spaces, slashes, semicolons (also full width), commas, bars


def _digit_parts(quote):
    """The parts of a quote that hold a digit, such as model names and ranges, with end punctuation cut."""
    parts = (x.strip(".:;,()[]") if x.count("(") != x.count(")") else x.strip(".:;,") for x in _PART_SPLIT.split(str(quote)))
    return [x.lower() for x in parts if x and any(ch.isdigit() for ch in x)]


def quote_on_page(quote, page_text):
    """True when every word of the quote is on the page (case, spaces and punctuation ignored), AND every part
    that holds a digit is on the page as printed, spaces ignored (a misread range such as
    "SUN-(3-6)K" for the printed "SUN-(3.6-8)K" passed the word test). Parts are tested one by one, because a
    table row may come out of the PDF in another order."""
    words = _tokens(quote)
    if not words or not page_text:
        return False
    page = set(_tokens(page_text))
    if not all(w in page for w in words):
        return False
    flat = re.sub(r"\s+", "", str(page_text)).lower()
    return all(part in flat for part in _digit_parts(quote))


def norm_signal(label):
    """One name per signal, whatever each maker calls it: CANH, CAN.H, CAN-H -> CANH; 485_A, RS485-A -> RS485A."""
    s = re.sub(r"[^a-z0-9]", "", str(label).lower())
    s = s.replace("cah", "can")  # one maker's typo, "CAH-L"
    s = re.sub(r"^(bat|inv|bms)(?=can|485|rs485)", "", s)  # Luxpower prints "BAT CAN H", "BAT 485 B"
    if s.startswith("rs485"):
        s = s[2:]
    if s in ("gnd485", "485gnd"):
        return "GND485"
    if s in ("cangnd", "gndcan"):
        return "CANGND"
    if s.startswith("485") and len(s) == 4:
        return "RS485" + s[3].upper()
    m = re.fullmatch(r"can\d*(h|hi|high|l|lo|low)\d?", s)  # version 5 (G10): "CANH1", the CAN-H of port 1  # also "CAN Hi", "CAN_LO" (Sol-Ark)  # CAN2H, CAN1-L: one maker numbers its CAN ports
    if m:
        return "CANH" if m.group(1).startswith("h") else "CANL"
    if s in ("canh", "canhigh"):
        return "CANH"
    if s in ("canl", "canlow"):
        return "CANL"
    if s in ("gnd", "ground"):
        return "GND"
    return s.upper()


def text_signals(text):
    """CAN-H and CAN-L in a page's words, as one word or up to three neighbour words ("BMS_CANH", "CAN H")."""
    words = str(text).split()
    return {sig for i in range(len(words)) for n in (1, 2, 3)
            if (sig := norm_signal(" ".join(words[i:i + n]))) in ("CANH", "CANL")}


def validate_list_answer(raw, page_texts):
    """raw: the model's dict. page_texts: {(doc, page): text} of the pages that were sent."""
    out = {"verdict": "papers_silent", "evidence": [], "downgraded": [],
           "setting": None, "link": None, "reason": ""}
    if not isinstance(raw, dict):
        out["downgraded"].append("reply: no JSON object")
        return out
    out["setting"] = raw.get("setting")
    out["link"] = raw.get("link")
    out["reason"] = str(raw.get("reason", ""))[:500]
    verdict = raw.get("verdict")
    if verdict not in VERDICTS:
        out["downgraded"].append(f"verdict: {verdict!r} is not one of {VERDICTS}")
        return out
    checked = []
    for ev in raw.get("evidence") or []:
        if not isinstance(ev, dict):
            continue
        key = (ev.get("doc"), _as_int(ev.get("page")))
        text = page_texts.get(key)
        ok = text is not None and quote_on_page(ev.get("quote", ""), text)
        checked.append({"doc": key[0], "page": key[1], "quote": str(ev.get("quote", ""))[:300], "checked": ok})
    out["evidence"] = checked
    if verdict in NEEDS_QUOTE and not any(e["checked"] for e in checked):
        out["downgraded"].append(f"{verdict}: no quote was found on the page it names")
        return out
    out["verdict"] = verdict
    return out


def _as_int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _port(raw_port, page_texts, side, why):
    if not isinstance(raw_port, dict):
        why.append(f"{side}_port: missing")
        return None
    key = (raw_port.get("doc"), _as_int(raw_port.get("page")))
    if key[1] is None:
        why.append(f"{side}_port: no page")
        return None
    if key not in page_texts:
        why.append(f"{side}_port: page {key[1]} of {key[0]} was not sent")
        return None
    pins = {}
    for k, v in (raw_port.get("pins") or {}).items():
        n = _as_int(k)
        if n is not None and 1 <= n <= 8 and v not in (None, ""):
            pins[n] = str(v)
    if not pins:
        why.append(f"{side}_port: no pin table")
        return None
    return {"doc": key[0], "page": key[1], "name": str(raw_port.get("name", "")), "pins": pins}


def validate_wiring(raw, page_texts):
    out = {"a_port": None, "b_port": None, "wires_answer": "papers_silent", "wires": None,
           "must_not": [], "settings": [], "notes": "", "downgraded": [], "left_out": []}
    if not isinstance(raw, dict):
        out["downgraded"].append("reply: no JSON object")
        return out
    out["notes"] = str(raw.get("notes", ""))[:1000]
    for s in raw.get("settings") or []:
        if isinstance(s, dict) and _as_int(s.get("page")) is not None and s.get("setting"):
            out["settings"].append({"box": str(s.get("box", "")), "setting": str(s["setting"]),
                                    "doc": s.get("doc"), "page": _as_int(s.get("page"))})
    for m in raw.get("must_not") or []:
        if isinstance(m, dict) and _as_int(m.get("page")) is not None:
            out["must_not"].append({"side": m.get("side"), "pins": [p for p in (_as_int(x) for x in m.get("pins") or []) if p],
                                    "why": str(m.get("why", ""))[:300], "doc": m.get("doc"), "page": _as_int(m.get("page"))})
    why = out["downgraded"]
    ports = {s: _side_ports(raw, s, page_texts, why) for s in ("a", "b")}
    a = ports["a"][0] if len(ports["a"]) == 1 else None
    b = ports["b"][0] if len(ports["b"]) == 1 else None
    out["a_port"], out["b_port"] = a, b
    for s, other in (("a", b), ("b", a)):
        if len(ports[s]) > 1 and other is not None and _can_pins(other):
            # Rule A: two inverter ports with other CAN pins. No single cable; name both and ask.
            blind = next((p for p in ports[s] if p.get("no_print")), None)
            if blind:
                out.update({"wires_answer": "unsure", "wires": None, "unsure": {
                    "side": s, "doc": blind["doc"], "page": blind["page"], "port": blind["name"], "how": "print",
                    "text": "This paper prints two layouts for this port and no words that tell them apart. "
                            "Read it here:"}})
                return out
            out["wires_answer"], out["ports"] = "choose_port", ports
            out["port_choice"] = {"side": s, "ports": [
                {"name": p["name"], "doc": p["doc"], "page": p["page"], "use": p["use"],
                 "can_h": _can_pins(p)[0], "can_l": _can_pins(p)[1]} for p in ports[s]],
                "told_apart_by_print": any(p.get("tell_apart") and p["name"] == p["tell_apart"].strip()
                                           for p in ports[s])}
            return out
    if raw.get("_wrong_port"):
        out["wrong_port"] = raw.pop("_wrong_port")
    if raw.get("wires_answer") != "map" and a is not None and b is not None and _can_pins(a) and _can_pins(b):
        # Version 5 (row G10): "the papers do not say" may not go against its own two pin tables. The code joins CAN-H
        # to CAN-H and CAN-L to CAN-L; the witness check still has to agree on both sides.
        why.append(f"answer said the papers do not say, but both pin tables hold CAN-H and CAN-L ({a['name']}, "
                   f"{b['name']}): the code joins them")
        (ah, al), (bh, bl) = _can_pins(a), _can_pins(b)
        raw = dict(raw, wires_answer="map", wires=[{"signal": "CANH", "a_pin": ah, "b_pin": bh},
                                                   {"signal": "CANL", "a_pin": al, "b_pin": bl}])
    if raw.get("wires_answer") != "map":
        return out
    if a is None or b is None:
        why.append("map: both pin tables with their pages are needed")
        return out
    wires = []
    for w in raw.get("wires") or []:
        ap, bp = _as_int(w.get("a_pin")), _as_int(w.get("b_pin"))
        if ap not in a["pins"] or bp not in b["pins"]:
            why.append(f"wire {w}: a pin is not in its table")
            return out
        sa, sb = norm_signal(a["pins"][ap]), norm_signal(b["pins"][bp])
        if "GND" in sa and "GND" in sb and not (sa == sb == "CANGND"):
            # published tables contradict each other on grounds, so a ground wire is
            # drawn only when both papers name a CAN ground. Else it is left out with the reason; CAN-H and CAN-L stand.
            out["left_out"].append({"a_pin": ap, "b_pin": bp, "a_label": a["pins"][ap], "b_label": b["pins"][bp],
                                    "why": f"this ground wire joins {a['pins'][ap]} to {b['pins'][bp]}; a ground wire is "
                                           "drawn only when both papers name a CAN ground, so it is left out"})
            continue
        if sa not in ("CANH", "CANL") and sb not in ("CANH", "CANL") and not (sa == sb == "CANGND"):
            # Row C4: only a CAN wire can drop the map. Any other wire is left out with its reason.
            out["left_out"].append({"a_pin": ap, "b_pin": bp, "a_label": a["pins"][ap], "b_label": b["pins"][bp],
                                    "why": f"this wire joins {a['pins'][ap]} to {b['pins'][bp]}; only CAN-H and CAN-L "
                                           "are drawn, so it is left out"})
            continue
        if not _same_signal(sa, sb):
            why.append(f"wire {w}: joins {a['pins'][ap]} to {b['pins'][bp]}")
            return out
        wires.append({"signal": norm_signal(w.get("signal") or a["pins"][ap]), "a_pin": ap, "b_pin": bp,
                      "a_label": a["pins"][ap], "b_label": b["pins"][bp]})
    if not wires:
        why.append("map: no wires")
        return out
    out["wires"] = wires
    out["wires_answer"] = "map"
    return out


GROUNDS = {"GND", "GND485", "CANGND"}


def _same_signal(sa, sb):
    """Strict: two grounds with different names (GND_485, CAN-GND) are not taken as one."""
    return sa == sb


# Version 5: an inverter port with one of these names is never its battery port,
# even when it is the only port with CAN pins on the pages we sent (SolaX PARALLEL_1). The name only: a "use" text may
# name a meter in passing.
NOT_BATTERY_PORT = re.compile(r"parallel|meter|\bct\b|\bdrm\b|\bems\b|ethernet|\blan\b|debug|\bsync|\bdry\b|wi-?fi",
                              re.I)

# Rule A: a port for batteries among themselves is not a port for the inverter.
NOT_FOR_INVERTER = re.compile(r"parallel|link|cascad|expan|between batter|battery to battery", re.I)


def _can_pins(port):
    h = [n for n, lab in port["pins"].items() if norm_signal(lab) == "CANH"]
    lo = [n for n, lab in port["pins"].items() if norm_signal(lab) == "CANL"]
    return (h[0], lo[0]) if len(h) == 1 and len(lo) == 1 else None


def _side_ports(raw, side, page_texts, why):
    items = raw.get(f"{side}_ports")
    if items is None:
        items = [raw[f"{side}_port"]] if raw.get(f"{side}_port") is not None else []
    ports = []
    for rp in items if isinstance(items, list) else []:
        p = _port(rp, page_texts, side, why)
        if p:
            p["use"] = str((rp or {}).get("use", ""))[:200]
            p["tell_apart"] = str((rp or {}).get("tell_apart") or "")[:120]
            ports.append(p)
    if side == "a":
        wrong = [p for p in ports if NOT_BATTERY_PORT.search(p["name"])]
        ports = [p for p in ports if not NOT_BATTERY_PORT.search(p["name"])]
        if wrong and not ports:
            why.append(f"a_port: {wrong[0]['name']} is not a battery port")
            raw.setdefault("_wrong_port", {"side": "a", "doc": wrong[0]["doc"], "page": wrong[0]["page"],
                                           "name": wrong[0]["name"]})
    for_inv = [p for p in ports if "inverter" in (p["name"] + " " + p["use"]).lower()
               or not NOT_FOR_INVERTER.search(p["name"] + " " + p["use"])] or ports
    with_can = [p for p in for_inv if _can_pins(p)]
    layouts = []
    for p in with_can:
        if _can_pins(p) not in layouts:
            layouts.append(_can_pins(p))
    keep = [dict(next(p for p in with_can if _can_pins(p) == lay)) for lay in layouts]
    names = [p["name"] for p in keep]
    squash = lambda t: re.sub(r"[^a-z0-9]", "", str(t).lower())  # noqa: E731
    for p in keep:
        if names.count(p["name"]) > 1:
            # One printed name, two layouts: a person must be asked about what they can see. The
            # paper's own words that tell the layouts apart (a colour, a version) name the buttons, only when they
            # stand on that page. No such words: the answer is unsure.
            words = p.get("tell_apart", "").strip()
            if words and squash(words) in squash(page_texts.get((p["doc"], p["page"]), "")):
                p["name"] = words
            else:
                h, lo = _can_pins(p)
                p["name"] = f"{p['name']} (CAN-H pin {h}, CAN-L pin {lo})"
                p["no_print"] = True
    return keep if len(keep) > 1 else (keep or for_inv[:1])


def wires_for_port(out, name):
    """The person picked a port by its printed name: the code draws CAN-H and CAN-L from the two pin tables."""
    side = out["port_choice"]["side"]
    port = next(p for p in out["ports"][side] if p["name"] == name)
    other = out["b_port" if side == "a" else "a_port"]
    a, b = (port, other) if side == "a" else (other, port)
    ca, cb = _can_pins(a), _can_pins(b)
    res = {k: v for k, v in out.items() if k not in ("port_choice", "ports")}
    res.update({"a_port": a, "b_port": b, "wires_answer": "map", "picked_port": name,
                "wires": [{"signal": sig, "a_pin": ca[i], "b_pin": cb[i], "a_label": a["pins"][ca[i]],
                           "b_label": b["pins"][cb[i]]} for i, sig in enumerate(("CANH", "CANL"))]})
    res["left_out"] = list(out.get("left_out") or []) + [
        {"why": "the ground wire is left out: draw it only where both papers name a CAN ground"}]
    return res
