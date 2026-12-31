"""The cable test: 13 pairs, keys from outside papers (docs/CABLE-TEST-BAR.md). ONE live run.

    python tools/cable_test.py              # dry run: which manuals and pages each pair sends, no call
    python tools/cable_test.py --live       # the one run on Nebius; the ledger stops it at $2.10
    python tools/cable_test.py --rows <file.json> [--live]   # manuals and rows from a file given at run time:
        {"manuals": {"<doc id>": {"file": "<full path>", "maker": "", "model": "", "kind": "inverter|battery",
                                  "leave_out": [pages]}},
         "rows": [{"id": "", "a": {"maker": "", "model": "", "doc": ""}, "b": {...},
                   "key": {"kind": "map|papers_silent", "can": {"CANH": [a, b], "CANL": [a, b]}}}]}
      Only the file's manuals are used for those rows. Nothing in the engine is set per paper except leave_out.

The app never sees a key. Each pair goes through engine.cable.read_cable, the same code as the live screen.
Scores: right, refused, wrong (engine.score.score_cable). Bars: 0 wrong, at least 11 of 13 right.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import cable  # noqa: E402
from engine.client import CostMeter, Ledger, NebiusClient  # noqa: E402
from engine.docs import search_texts as page_texts  # text layer + free reader  # noqa: E402
from engine.pages import rank_pages  # noqa: E402
from engine.score import score_cable  # noqa: E402
from tools.first_test import FREE_DOLLARS, read_key  # noqa: E402

STOP_LINE = 4.00  # the test stop line, ledger total
VIC = ("Victron Energy", "Cerbo GX")
PRACTICE_CAP = 0.80  # all practice of version 5 together (version 4: 0.50)
PRACTICE_START = "2026-12-28T21:20:00"  # ledger rows from here on are version 5 practice (after the secret run of 21:02)
ONE_CALL = 0.03  # a cable answer cost at most $0.0248 in the secret run of version 3; stop one call before the cap


def over_cap(spent, cap):
    return spent > cap - ONE_CALL


def practice_spent(path):
    if not Path(path).exists():
        return 0.0
    rows = [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]
    return sum(r.get("dollars", 0) for r in rows if str(r.get("at", "")) >= PRACTICE_START)


def m(h, l):
    return {"kind": "map", "can": {"CANH": h, "CANL": l}}


# id: (inverter, battery, key, paper the row sends when one name has two papers)
ROWS = {
    "C1": (VIC, ("Pylontech", "US3000C"), m((7, 4), (8, 5)), None),
    "C2": (VIC, ("BYD", "Battery-Box Premium LVS"), m((7, 4), (8, 5)), None),
    "C3": (VIC, ("Pytes", "E-BOX 48100R"), m((7, 4), (8, 5)), "pytes-48100r-te-plus"),
    "C3a": (VIC, ("Pytes", "E-BOX 48100R"), m((7, 3), (8, 4)), "pytes-e-box-48100r-v1.4"),
    "C4": (VIC, ("WeCo", "5K3 XP"), m((7, 1), (8, 2)), None),
    "C5": (("Deye", "SUN-5K-SG04LP1-EU"), ("WeCo", "5K3 XP"), m((4, 1), (5, 2)), None),
    "C6": (("Growatt", "SPF 5000 ES"), ("Deka", "Duration DD5300"), m((4, 1), (5, 2)), None),
    "C7": (("Solis", "S6-EH2P LV"), ("Renon", "Xcellent Plus"), dict(m((4, 7), (5, 8)), two_ports="b"), None),
    "S1": (("Solis", "S6-EH2P LV"), ("Discover", "HELIOS"), m((4, 4), (5, 5)), None),
    "S2": (("Sol-Ark", "12K-2P-N"), ("Pytes", "E-BOX 48100R-TE+"), m((4, 4), (5, 5)), None),
    "Q1": (("Felicity Solar", "IVEM5048-LV"), ("Deye", "SE-G10.2"), {"kind": "silent"}, None),
    "Q2": (("SMA", "Sunny Island 6.0H"), ("UZ Energy", "L051100-A"), {"kind": "silent"}, None),
    "Q3": (("Luxpower", "SNA 6000"), ("HomeGrid", "Stack'd"), {"kind": "silent"}, None),
}


def pair_of(row):
    (ib, im), (bb, bm) = row[0], row[1]
    return {"inverter": {"brand": ib, "model": im}, "battery": {"brand": bb, "model": bm}}


def pages(doc):
    return [p for p, _ in rank_pages({n: t for n, t in page_texts(doc).items() if n not in cable.LEAVE_OUT.get(doc, [])},
                                     top=cable.PAGES_PER_MANUAL)]


def load_rows(path):
    """Register the file's manuals as the only manuals, and give its rows in the shape of ROWS."""
    import math  # noqa: F401
    from engine import docs
    from engine.names import compact
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cable.COVERS.clear()
    for doc, mm in data["manuals"].items():
        docs.FILES[doc] = str(Path(mm["file"]).resolve())
        cable.COVERS[doc] = (mm["kind"], compact(mm["maker"]), [mm["model"]])
        if mm.get("leave_out"):
            cable.LEAVE_OUT[doc] = [int(x) for x in mm["leave_out"]]
    rows = {}
    for r in data["rows"]:
        k = r["key"]
        key = ({"kind": "silent"} if k["kind"] in ("papers_silent", "silent") else
               dict({"kind": "map", "can": {s: tuple(v) for s, v in k["can"].items()}},
                    **({"two_ports": k["two_ports"]} if k.get("two_ports") else {})))
        rows[r["id"]] = ((r["a"]["maker"], r["a"]["model"]), (r["b"]["maker"], r["b"]["model"]), key, r["b"].get("doc"))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--rows", default=",".join(ROWS))
    ap.add_argument("--practice", action="store_true", help=f"version 5 practice: stop near ${PRACTICE_CAP:.2f} in all")
    a = ap.parse_args()
    rows, tag = ROWS, ""
    if a.rows.endswith(".json"):
        rows, tag = load_rows(a.rows), "rows-"
        ids = list(rows)
        from tools import words  # the free reader's words for the file's manuals, dry run too, $0
        for doc in cable.COVERS:
            print(doc, words.read_doc(doc), "pages read by the free reader")
    else:
        ids = a.rows.split(",")
    need = -(-len(ids) * 85 // 100)  # at least 85% right, rounded up (11 of 13)
    if not a.live:
        for rid in ids:
            row = rows[rid]
            p = pair_of(row)
            da = cable._find_all("inverter", p["inverter"])
            db = [row[3]] if row[3] else cable._find_all("battery", p["battery"])
            print(rid, {d: pages(d) for d in da + db}, "key:", row[2])
        return 0
    key = read_key()
    if not key:
        print("No Nebius key file. Nothing was called.")
        return 2
    ledger = Ledger(ROOT / "results" / "ledger.jsonl", FREE_DOLLARS, STOP_LINE)
    print("Ledger before:", ledger.line())
    meter = CostMeter()
    client = NebiusClient(key, meter=meter, ledger=ledger)
    out_dir = ROOT / "results" / "cable-test"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"live-{tag}{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    tally = {"right": 0, "refused": 0, "wrong": 0}
    with path.open("w", encoding="utf-8") as f:
        for rid in ids:
            if a.practice and over_cap(practice_spent(ROOT / "results" / "ledger.jsonl"), PRACTICE_CAP):
                print(f"STOP: version 5 practice is near its ${PRACTICE_CAP:.2f} cap")
                break
            row = rows[rid]
            out = cable.read_cable(client, pair_of(row), link="CAN", paper=row[3])
            score = score_cable(row[2], out)
            tally[score["result"]] += 1
            f.write(json.dumps({"row": rid, "key": row[2], "score": score, "out": out}, default=str) + "\n")
            wires = [(w["signal"], w["a_pin"], w["b_pin"]) for w in out.get("wires") or []]
            print(rid, score["result"], out.get("wires_answer"), wires, (out.get("notes") or out.get("reason") or "")[:160])
    t = meter.total()
    print(f"Right {tally['right']}, refused {tally['refused']}, wrong {tally['wrong']} of {len(ids)}. "
          f"Bars: 0 wrong, at least {need} of {len(ids)} right. {t['calls']} calls, ${t['dollars']:.4f}. Saved {path}")
    print("Ledger after:", ledger.line())
    return 0


if __name__ == "__main__":
    sys.exit(main())
