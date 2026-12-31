"""Practice for rules A and B on papers that are NOT in the 13 rows of docs/CABLE-TEST-BAR.md.

    python tools/practice_ports.py            # NVIDIA's free endpoint, same model, real spend $0
    python tools/practice_ports.py --dry-run  # no call

Pairs: Luxpower LXP 3-6K (it prints two layouts) with Pylontech US3000C; Victron GX with BYD HVS; the old P00, P01, P03.
Each reply is saved in results/practice-ports/. The key is read from its file and never printed.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import cable, docs  # noqa: E402
from engine.client import CostMeter, Ledger, NebiusClient  # noqa: E402
from engine.score import score_cable  # noqa: E402
from tools.first_test import FREE_DOLLARS, NVIDIA, read_key  # noqa: E402

PRACTICE_CAP = 0.05  # practice spends at most $0.05 (it was $0.10)
STOP_LINE = 4.00  # the ledger stop for every test run

PRACTICE_DOCS = {
    "luxpower-lxp-3-6k": ("manuals/cable-test/luxpower_lxp_3-6k_hybrid_manual.pdf", "inverter", "luxpower", ["LXP 3-6K"]),
    "victron-gx-manual": ("manuals/cable-test/victron_gx_manual.pdf", "inverter", "victron", ["Cerbo GX"]),
    "byd-hvs-hvm": ("manuals/cable-test/byd_hvs_hvm_operating_manual.pdf", "battery", "byd", ["Battery-Box Premium HVS"]),
}

PAIRS = {
    "X1": ({"brand": "Luxpower", "model": "LXP 3-6K"}, {"brand": "Pylontech", "model": "US3000C"}, "CAN"),
    "X2": ({"brand": "Victron Energy", "model": "Cerbo GX"}, {"brand": "BYD", "model": "Battery-Box Premium HVS"}, "CAN"),
    "P00": ({"brand": "Felicity Solar", "model": "IVEM5048-LV"}, {"brand": "Deye", "model": "SE-G10.2"}, None),
    "P01": ({"brand": "Deye", "model": "SUN-5K-SG04LP1-EU"}, {"brand": "Pylontech", "model": "US3000C"}, "CAN"),
    "P03": ({"brand": "Victron Energy", "model": "MultiPlus-II 48/5000"}, {"brand": "Deye", "model": "SE-G5.1 Pro-B"}, "CAN"),
}
# The four rows of the first cable test that failed are used up, so they are practice now.
from tools.cable_test import ROWS  # noqa: E402
for _rid in ("C4", "C5", "C6", "S2"):
    (_ib, _im), (_bb, _bm), _key, _ = ROWS[_rid]
    PAIRS[_rid] = ({"brand": _ib, "model": _im}, {"brand": _bb, "model": _bm}, "CAN")
KEYS = {rid: ROWS[rid][2] for rid in ("C4", "C5", "C6", "S2")}


def table_picture(reverse):
    """A pin table drawn by code, pins 1 to 8 or 8 to 1: the picture witness must give the same pins for both."""
    import io
    from PIL import Image, ImageDraw, ImageFont
    labels = ["CAN H", "CAN L", "GND", "NC", "NC", "NC", "485 A", "485 B"]
    order = list(range(8, 0, -1)) if reverse else list(range(1, 9))
    im = Image.new("RGB", (1700, 260), "white")
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", 34)
    except OSError:
        font = ImageFont.load_default()
    d.text((20, 40), "Pin", fill="black", font=font)
    d.text((20, 160), "Definition", fill="black", font=font)
    for k, pin in enumerate(order):
        x = 230 + k * 180
        d.rectangle([x - 10, 20, x + 170, 240], outline="black", width=2)
        d.text((x + 60, 40), str(pin), fill="black", font=font)
        d.text((x, 160), labels[pin - 1], fill="black", font=font)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def register():
    for doc, (path, side, maker, models) in PRACTICE_DOCS.items():
        docs.FILES[doc] = path
        cable.COVERS[doc] = (side, maker, models)


def short(out):
    wires = [(w["signal"], w["a_pin"], w["b_pin"]) for w in out.get("wires") or []]
    return {"answer": out.get("wires_answer"), "wires": wires, "manuals": out.get("manuals"),
            "port_choice": out.get("port_choice"), "paper_choice": out.get("paper_choice"),
            "downgraded": out.get("downgraded"), "notes": out.get("notes")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pairs", default=",".join(PAIRS))
    ap.add_argument("--provider", choices=["nvidia", "nebius"], default="nvidia")
    ap.add_argument("--flip", action="store_true", help="only the turned-around table test: two short calls")
    a = ap.parse_args()
    register()
    if a.dry_run:
        for pid in a.pairs.split(","):
            inv, bat, _ = PAIRS[pid]
            print(pid, cable.manuals_for({"inverter": inv, "battery": bat}))
        return 0
    meter = CostMeter()
    if a.provider == "nvidia":
        key = read_key(NVIDIA["key_file"])
        if not key:
            print("No NVIDIA key file. Nothing was called.")
            return 2
        client = NebiusClient(key, meter=meter, ledger=None, base_url=NVIDIA["base_url"], model_alias=NVIDIA["alias"],
                              min_interval=NVIDIA["min_interval"], label="NVIDIA")
    else:
        key = read_key()
        if not key:
            print("No Nebius key file. Nothing was called.")
            return 2
        ledger = Ledger(ROOT / "results" / "ledger.jsonl", FREE_DOLLARS, STOP_LINE)
        print("Ledger before:", ledger.line())
        client = NebiusClient(key, meter=meter, ledger=ledger)
    out_dir = ROOT / "results" / "practice-ports"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{a.provider}-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    if a.flip:
        from engine import witness
        res = {}
        for rev in (False, True):
            rows, cost = witness.look_cells(client, table_picture(rev))
            res["8 to 1" if rev else "1 to 8"] = {s: sorted(v) for s, v in witness.join_cells(rows).items()}
            print("pins", "8 to 1" if rev else "1 to 8", "->", res["8 to 1" if rev else "1 to 8"], "cells:", rows)
        print("SAME PINS" if res["1 to 8"] == res["8 to 1"] == {"CANH": [1], "CANL": [2]} else "NOT THE SAME")
        print(f"${meter.total()['dollars']:.4f}")
        if a.provider == "nebius":
            print("Ledger after:", ledger.line())
        return 0
    with path.open("w", encoding="utf-8") as f:
        for pid in a.pairs.split(","):
            inv, bat, link = PAIRS[pid]
            if meter.total()["dollars"] > PRACTICE_CAP - 0.02:
                print(f"STOP: practice is near its ${PRACTICE_CAP:.2f} cap")
                break
            out = cable.read_cable(client, {"inverter": inv, "battery": bat}, link=link)
            score = score_cable(KEYS[pid], out)["result"] if pid in KEYS else "no key"
            f.write(json.dumps({"pair": pid, "score": score, "out": out}, default=str) + "\n")
            print(pid, score, json.dumps(short(out), default=str)[:700], "| witness", out.get("witness"),
                  "| unsure", (out.get("unsure") or {}).get("second"))
    t = meter.total()
    spend = "real spend $0 (NVIDIA free endpoint)" if a.provider == "nvidia" else "real Nebius spend"
    print(f"{t['calls']} calls; ${t['dollars']:.4f} at Nebius prices; {spend}. Saved {path}")
    if a.provider == "nebius":
        print("Ledger after:", ledger.line())
    return 0


if __name__ == "__main__":
    sys.exit(main())
