"""The rows the app offers for every pair we know, and the code's answer for each row: free, no model call.

    python tools/rows_table.py snap OUT.json          -> every pair: the offered rows, and kind and setting per row
    python tools/rows_table.py diff BEFORE AFTER MD   -> a table of every pair whose rows, answer or setting changed

The pairs: data/pairs.jsonl, data/pairs-third.jsonl, and the pairs typed in our own test walks (BLIND below).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import rows  # noqa: E402
from tools.first_test import lists_for  # noqa: E402

BLIND = [  # pairs typed in our own test walks
    {"id": "B01", "inverter": {"brand": "Deye", "model": "SUN-6K-SG04LP1-EU"}, "battery": {"brand": "Pylontech", "model": "US3000C"}},
    {"id": "B02", "inverter": {"brand": "Pylontech", "model": "US3000C"}, "battery": {"brand": "Deye", "model": "SUN-6K-SG04LP1-EU"}},
    {"id": "B03", "inverter": {"brand": "Victron Energy", "model": "MultiPlus-II 48/5000"}, "battery": {"brand": "Deye", "model": "SE-G5.1 Pro-B"}},
]


def pairs():
    out = []
    for f in ("pairs.jsonl", "pairs-third.jsonl"):
        out += [json.loads(x) for x in (ROOT / "data" / f).read_text(encoding="utf-8").splitlines() if x.strip()]
    return out + BLIND


def _ref(r):
    ref = r["ref"]
    return f"{ref['doc']} p{ref['page']} " + (f"row {ref['row']}" if "row" in ref else f"col {ref['col']}" if "col" in ref
                                                else f"title line {ref.get('line')}")


def snap():
    out = {}
    for p in pairs():
        ids = lists_for(p)
        c = rows.candidates(p, ids)
        offered = []
        for r in c["rows"]:
            kind, setting = "cannot confirm", None
            if r["can_confirm"]:
                j = rows.judge(p, ids, r["ref"], offered=c["rows"])
                kind, setting = j["kind"], j.get("setting")
            offered.append({"row": _ref(r), "kind": kind, "setting": setting})
        out[p["id"]] = {"pair": f"{p['inverter']['brand']} {p['inverter']['model']} + {p['battery']['brand']} "
                                f"{p['battery']['model']}", "found_by": c["found_by"], "rows": offered}
    return out


def _say(v):
    if not v["rows"]:
        return f"{v['found_by']}: no row"
    return "; ".join(f"{r['row']}: {r['kind']}" + (f" ({r['setting']})" if r["setting"] else "") for r in v["rows"])


def diff(before, after):
    lines = ["| Pair | | Before | After |", "| --- | --- | --- | --- |"]
    n = 0
    for k, a in after.items():
        b = before.get(k)
        if b is None or b != a:
            n += 1
            lines.append(f"| {k} | {a['pair']} | {_say(b) if b else 'not in the old set'} | {_say(a)} |")
    return n, "\n".join(lines)


if __name__ == "__main__":
    if sys.argv[1] == "snap":
        Path(sys.argv[2]).write_text(json.dumps(snap(), indent=1, ensure_ascii=False), encoding="utf-8")
    elif sys.argv[1] == "diff":
        n, table = diff(*(json.loads(Path(x).read_text(encoding="utf-8")) for x in sys.argv[2:4]))
        Path(sys.argv[4]).write_text(table + "\n", encoding="utf-8")
        print(n, "pairs changed")
