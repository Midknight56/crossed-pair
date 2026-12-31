"""The free check of the typed names, before the row question.

    check(pair) -> None, or {"swap": bool, "maybe": [{"side", "brand", "model"}]}

"swap" is True only when we hold no manual for a side as typed and hold both manuals the other way round. "maybe"
holds, for each side we hold no manual for, the one held name close to the typed one. The person picks; the app never
changes a name by itself. Reads engine.cable.COVERS only: code, no AI call, no money.
"""
import re

from engine.cable import COVERS, manuals_for
from engine.names import compact

BRANDS = {"victron": "Victron Energy", "deye": "Deye", "felicity": "Felicity", "pylontech": "Pylontech",
          "growatt": "Growatt", "solis": "Solis", "solark": "Sol-Ark", "sma": "SMA", "luxpower": "LuxPower",
          "byd": "BYD", "pytes": "Pytes", "weco": "WECO", "deka": "Deka", "discover": "Discover", "renon": "Renon",
          "uz": "UZ", "homegrid": "HomeGrid"}


def _roman(s):
    """In a model name 2 and II are the same (Found in our own test walk: "Multiplus 2" for MultiPlus-II)."""
    return re.sub(r"(?<![A-Za-z])II(?![A-Za-z])", "2", s or "", flags=re.I)


def _digits(s):
    return re.sub(r"\D", "", compact(_roman(s)))


def _edits(a, b):
    """Letters to change, add or drop, with two letters side by side swapped counted as one ("UE" for "EU")."""
    d = [[i + j if not i * j else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def _close(typed, held):
    """One typing mistake at most. "IVEM6048-LV" for "IVEM6048-II" is two: a sister model, not a typo."""
    return _edits(compact(typed), compact(held)) <= 1


def _one_close(kind, part):
    brand, model = part.get("brand", ""), part.get("model", "")
    found = {}
    for k, maker, models in COVERS.values():
        if k != kind:
            continue
        brand_ok = compact(brand).startswith(maker) or _close(brand, maker)
        for m in models:
            if brand_ok and _digits(m) == _digits(model) and (compact(_roman(m)) == compact(_roman(model))
                                                              or _close(_roman(model), _roman(m))):
                found[(maker, compact(m))] = {"brand": BRANDS.get(maker, maker), "model": m}
    return list(found.values())[0] if len(found) == 1 else None


def _brand_close(kind, part):
    """The held brand one letter off the typed one ("Dey" for Deye), with the typed model: the brand is asked about
    first. None when the typed brand is a held brand, or is close to none or to two."""
    brand = compact(part.get("brand", ""))
    makers = {maker for k, maker, _ in COVERS.values() if k == kind}
    if not brand or any(brand.startswith(m) for m in makers):
        return None
    near = [m for m in makers if _close(brand, m)]
    return {"brand": BRANDS.get(near[0], near[0]), "model": part.get("model", "")} if len(near) == 1 else None


def _near_models(kind, part):
    """For a held brand typed exactly: its held models with one letter or digit added or dropped ("SPF 500 ES" for
    SPF 5000 ES, "US300C" for US3000C), at most 4, each a press for the person. A changed digit is a sister model,
    never offered (SUN-8K is not a typo of SUN-5K), and nor is a model two steps off (US5000 for US3000C)."""
    brand, model = compact(part.get("brand", "")), part.get("model", "")
    found = {}
    for k, maker, models in COVERS.values():
        if k != kind or not brand or not brand.startswith(maker):
            continue
        for m in models:
            typed, held = compact(_roman(model)), compact(_roman(m))
            if abs(len(typed) - len(held)) == 1 and _close(typed, held):
                found.setdefault(compact(m), {"brand": BRANDS.get(maker, maker), "model": m})
    return list(found.values())[:4]


def check(pair):
    held = manuals_for(pair)
    if held["a"] and held["b"]:
        return None
    swapped = {"inverter": pair["battery"], "battery": pair["inverter"]}
    back = manuals_for(swapped)
    if back["a"] and back["b"]:
        return {"swap": True, "maybe": []}
    maybe = []
    for side, kind, key in (("inverter", "inverter", "a"), ("battery", "battery", "b")):
        if held[key]:
            continue
        c = _one_close(kind, pair[side]) or _brand_close(kind, pair[side])
        for m in ([c] if c else _near_models(kind, pair[side])):
            maybe.append(dict(side=side, **m))
    return {"swap": False, "maybe": maybe} if maybe else None
