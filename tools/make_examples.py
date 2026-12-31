"""The two finished examples of the first screen: saved answers, no AI call ($0).

    python tools/make_examples.py

Each example runs the real engine through the local test server, with the saved real replies (tools/dev_server.py):
- Victron MultiPlus-II 48/5000 with Deye SE-G5.1 Pro-B: the cable is the real answer of
  version 5, read once by tools/save_example.py (results/examples/victron-deye-cable.json; 7 to 4, 8 to 5);
- Felicity Solar IVEM5048-LV with Deye SE-G10.2: the inverter's manual prints no pins (row Q1, right).
It writes app/examples/<id>.json, the held copy <id>.held.json, and the paper cuts in data/raw/cuts (git ignores them: run it again after
`python tools/fetch_papers.py` in a fresh copy).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools import dev_server  # noqa: E402
from engine.present import CABLES_SHOWN as SHOWN  # noqa: E402

EXAMPLES = {
    "victron-deye": (("Victron Energy", "MultiPlus-II 48/5000"), ("Deye", "SE-G5.1 Pro-B")),
    "felicity-deye": (("Felicity Solar", "IVEM5048-LV"), ("Deye", "SE-G10.2")),
}


SAVED = {"victron-deye": ROOT / "results" / "examples" / "victron-deye-cable.json"}


def run(inv, bat, saved=None, cable_out=None):
    from engine import confirm
    real = confirm.read_cable
    if saved:  # the cable question gets the saved real answer of version 5; every other step is the free stand-in
        cable_out = json.loads(saved.read_text(encoding="utf-8"))["out"]
    if cable_out:
        confirm.read_cable = lambda client, pair, link=None: json.loads(json.dumps(cable_out))
    try:
        return _run(inv, bat, saved)
    finally:
        confirm.read_cable = real


def _run(inv, bat, saved):
    server = dev_server.make_server()
    pair = {"id": "web", "inverter": {"brand": inv[0], "model": inv[1]}, "battery": {"brand": bat[0], "model": bat[1]}}
    res = server.answer("example", pair)
    if res.get("state") == "confirm_name":
        row = next(r for r in res["rows"] if r.get("can_confirm"))
        res = server.answer("example", pair, confirm={"ref": row["ref"], "answer": "yes"})
    elif res.get("state") == "not_found":
        res = server.answer("example", pair, confirm={"answer": "cable", "refused": []})
    res["example"] = True
    res["ask"] = {"inverter": pair["inverter"], "battery": pair["battery"]}
    res.get("answer", {}).pop("stand_in", None)
    if saved:
        res["answer"]["cable_source"] = "the real answer of version 5, read once on 28 Dec 2026 (tools/save_example.py)"
    return res


def held(res):
    """The copy the page opens while cables are held (engine.present.CABLES_SHOWN is False): no pin, no wire."""
    from engine import present
    res = json.loads(json.dumps(res))
    a = res.get("answer") or {}
    present.CABLES_SHOWN = False
    try:
        a["cable_view"] = present.hold(a.get("cable_view") or {}, a.get("cable") or {})
        res["answer"] = present.held_answer(a)
    finally:
        present.CABLES_SHOWN = SHOWN
    return res


def main():
    from engine import present
    present.CABLES_SHOWN = True  # the full copy: the answer once a secret run has passed
    dev_server.register()
    out = ROOT / "app" / "examples"
    out.mkdir(exist_ok=True)
    for name, (inv, bat) in EXAMPLES.items():
        res = run(inv, bat, SAVED.get(name))
        (out / f"{name}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        (out / f"{name}.held.json").write_text(json.dumps(held(res), ensure_ascii=False, indent=1), encoding="utf-8")
        cv = (res.get("answer") or {}).get("cable_view") or {}
        print(name, res.get("state"), cv.get("kind"), [(w["a"], w["b"]) for w in cv.get("wires") or []])


if __name__ == "__main__":
    main()
