"""Walk through the whole app like a new user, with REAL AI calls.

    python tools/walk.py            -> results/walk/walk-<time>.json, docs/screens/walk-<n>-<size>.png
    python tools/walk.py --free     the script's own try-out with saved replies, no call
    python tools/walk.py --only=4   one walk again
    python tools/walk.py --only=1 --base=http://127.0.0.1:8798/   through the host program (tools/host_dev.py serve)
    python tools/walk.py --only=1 --base=<address> --judge=env:NAME --max-dollars=0.05
        the judge door: the code comes from an environment variable (env:NAME) or a file (file:PATH, the whole file
        or its CROSSED_PAIR_JUDGE_CODE= line), goes out as the X-Judge-Code header and is never printed. --judge
        runs only with --max-dollars: no walk starts when the money so far plus $0.03 would pass it.

It starts the app on this PC (tools/dev_server.py with the real Nebius client, its own spend ledger), opens it in a
browser with no window, types into the four boxes like a person, presses the button and says "yes" where the app
asks. A walk fails on a script error, a blank screen, a wait over 60 seconds with no words, or pins on the screen that
are not the pins of the maker's table (keys: tools/cable_test.py ROWS and the saved example). It writes the time
from each button to the next screen, and whether the screen says what happens while it waits over 5 seconds.
Money: the walks stop before $0.25 (job), the ledger's stop line stays $4.00.
"""
import json
import re
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.client import CostMeter, Ledger, NebiusClient  # noqa: E402
from tools import dev_server  # noqa: E402
from tools.cable_test import STOP_LINE  # noqa: E402
from tools.first_test import FREE_DOLLARS, read_key  # noqa: E402
from tools.shoot_first import MEASURE, OUT, free_port  # noqa: E402

CAP = 0.25  # the job's money for all walks
ROOM = 0.03  # one walk costs about $0.01 to $0.02; no walk starts with less than this left
X = (7, 4), (8, 5)  # crossed: Victron VE.Can 7/8 to Deye PCS 4/5 (saved example, practice row P03)
WALKS = [  # name, size, the four boxes as typed, the key: ("map", (CAN-H a, b), (CAN-L a, b)) | (kind,)
    ("crossed", "desktop", ("Victron Energy", "MultiPlus-II 48/5000", "Deye", "SE-G5.1 Pro-B"), ("map",) + X),
    ("straight", "desktop", ("Sol-Ark", "12K-2P-N", "Pytes", "E-BOX 48100R-TE+"), ("map", (4, 4), (5, 5))),  # S2
    ("no pins printed", "desktop", ("Felicity Solar", "IVEM5048-LV", "Deye", "SE-G10.2"), ("silent",)),  # Q1
    # "not sure": no pair the app holds is unsure with version 5 (13 rows and 5 more pairs read sure, 28 Dec 2026,
    # tools/find_unsure.py). This pair was the guess; its real answer is straight, and both tables print it:
    # Growatt SPF 3500/5000 ES p8 "4 CANH, 5 CANL", Pylontech US3000C p19 "Pin4 CAN-H, Pin5 CAN-L". The free walk
    # (--free) still shows the unsure screen from a saved reply.
    ("not sure", "desktop", ("Growatt", "SPF 5000 ES", "Pylontech", "US3000C"),
     ("unsure",) if "--free" in sys.argv else ("map", (4, 4), (5, 5))),
    ("small letters", "desktop", ("victron energy", "multiplus-ii 48/5000", "deye", "se-g5.1 pro-b"), ("map",) + X),
    ("typing mistake", "desktop", ("Solis", "S6-EH2P LV", "Discover", "HELOIS"), ("map", (4, 4), (5, 5))),  # S1
    ("brand we do not hold", "desktop", ("Sungrow", "SH5.0RS", "Pylontech", "US3000C"), ("no answer",)),
    ("empty boxes", "desktop", ("", "", "", ""), ("bad ask",)),
    ("crossed", "phone390", ("Victron Energy", "MultiPlus-II 48/5000", "Deye", "SE-G5.1 Pro-B"), ("map",) + X),
]
SIZES = {"desktop": (1366, 900), "phone390": (390, 844)}
FINAL = ".fig.v2, .state.error, #yes, #cable, .notfound, .state.bad"
SCREEN = """() => { const m = document.querySelector('main') || document.body;
  const busy = document.querySelector('.state.loading');
  return { text: (m.innerText || '').trim().length, busy: busy ? busy.innerText.trim() : null }; }"""
CAPTION = re.compile(r"CAN high: pin (\d+) to pin (\d+), CAN low: pin (\d+) to pin (\d+)")


def watch(page, until, fails, name, timeline):
    """Wait for a selector; every 0.5 s note the words on screen. Fails on a blank screen or 60 s with no words."""
    t0, last_words = time.time(), time.time()
    while True:
        if page.query_selector(until):
            return time.time() - t0
        s = page.evaluate(SCREEN)
        now = time.time()
        if s["text"]:
            last_words = now
        else:
            fails.append(f"{name}: a blank screen at {now - t0:.1f} s")
        if s["busy"] and now - t0 > 5:
            timeline.setdefault("said_after_5s", s["busy"])
        if now - last_words > 60 or now - t0 > 180:
            fails.append(f"{name}: no answer in {now - t0:.0f} s")
            return None
        page.wait_for_timeout(500)


def kind_on_screen(page):
    return page.evaluate("""() => (document.querySelector('.fig.v2 .check') && 'map')
      || (document.querySelector('.two-layouts') && 'unsure')
      || (document.querySelector('.choose') && 'choose')
      || (document.querySelector('.fig.v2 .nocable') && /not sure/i.test(document.querySelector('.fig.v2 .nocable').innerText) && 'unsure')
      || (document.querySelector('.fig.v2 [class*="ask"], .fig.v2 .askmaker') && 'silent')
      || (document.querySelector('.fig.v2') && 'other')
      || (document.querySelector('.state.error') && 'error') || 'none'""")


def judge_code(arg):
    """The judge code from "env:NAME" or "file:PATH". Never printed. SystemExit when none is found."""
    import os
    how, _, where = str(arg).partition(":")
    code = None
    if how == "env":
        code = (os.environ.get(where) or "").strip()
    elif how == "file" and Path(where).is_file():
        text = Path(where).read_text(encoding="utf-8")
        line = next((ln.split("=", 1)[1] for ln in text.splitlines() if ln.startswith("CROSSED_PAIR_JUDGE_CODE=")), None)
        code = (line if line is not None else text).strip()
    if not code:
        raise SystemExit("No judge code found there (give --judge=env:NAME or --judge=file:PATH). Nothing was called.")
    return code


def main():
    judge = next((a[8:] for a in sys.argv if a.startswith("--judge=")), None)
    cap = next((a[14:] for a in sys.argv if a.startswith("--max-dollars=")), None)
    if judge is not None and cap is None:
        print("--judge runs only with --max-dollars=<dollars>. Nothing was called.")
        return 2
    code = judge_code(judge) if judge is not None else None
    limit = float(cap) if cap is not None else CAP
    free = "--free" in sys.argv  # the script's own try-out: saved replies, no call, $0
    # --expect-paused=<why>: a row paused for that reason, with no fault, counts as a pass (tools/host_rehearse.py)
    expect = next((a[16:] for a in sys.argv if a.startswith("--expect-paused=")), None)
    shots = next((Path(a[8:]) for a in sys.argv if a.startswith("--shots=")), OUT)  # where the pictures go
    saved = next((Path(a[6:]) for a in sys.argv if a.startswith("--out=")), None)  # where the result goes
    meter = CostMeter()
    dev_server.register()
    if not free:
        key = read_key()
        if not key:
            print("No Nebius key file. Nothing was called.")
            return 2
        ledger = Ledger(ROOT / "results" / "ledger.jsonl", FREE_DOLLARS, STOP_LINE)
        print("Ledger before:", ledger.line())
        dev_server.CLIENT = NebiusClient(key, meter=meter, ledger=ledger)
    base = next((a[7:] for a in sys.argv if a.startswith("--base=")), None)  # a host already running (tools/host_dev.py)
    httpd = None
    if base is None:
        dev_server.SERVER = dev_server.make_server()
        port = free_port()
        httpd = ThreadingHTTPServer(("127.0.0.1", port), dev_server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{port}/"
    host_dollars = []  # with --base the calls happen in the host: its replies say what they cost
    replies = []  # the host's replies of one walk: the last one says its door, and why when there was no live answer
    shots.mkdir(parents=True, exist_ok=True)
    rows = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--mute-audio"])
        only = {int(x) for a in sys.argv if a.startswith("--only=") for x in a[7:].split(",")}
        for n, (name, size, boxes, want) in enumerate(WALKS, 1):
            if only and n not in only:
                continue
            spent = meter.total()["dollars"]
            so_far = spent + sum(r.get("dollars", 0) for r in rows)
            host_dollars.clear()
            replies.clear()
            if so_far + ROOM > limit:
                rows.append({"n": n, "walk": name, "size": size, "result": "not walked", "why": f"${spent:.4f} spent"})
                continue
            w, h = SIZES[size]
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1,
                                extra_http_headers={"X-Judge-Code": code} if code else None)
            page = ctx.new_page()
            fails, timeline = [], {}
            page.on("pageerror", lambda e: fails.append(f"script error {e}"))
            page.on("response", lambda r: "/api/answer" in r.url and (replies.append(r.json() or {}), host_dollars.append(
                (replies[-1]).get("dollars") or 0.0)) if r.ok else None)
            page.on("console", lambda m: m.type == "error" and fails.append(f"console {m.text}"))
            page.goto(base)
            for k, v in zip(("ib", "im", "bb", "bm"), boxes):
                if v:
                    page.type(f"#{k}", v, delay=25)
            page.click("#go")
            t_list = watch(page, FINAL, fails, name, timeline)
            t_cable = None
            if page.query_selector("#yes"):
                page.wait_for_timeout(800)  # a person reads the row
                page.click("#yes")
                t_cable = watch(page, ".fig.v2, .state.error", fails, name, timeline)
            elif page.query_selector("#cable"):
                page.wait_for_timeout(800)
                page.click("#cable")
                t_cable = watch(page, ".fig.v2, .state.error", fails, name, timeline)
            if page.query_selector("button.maybe"):  # a person taps "Did you mean ...?" and goes on
                page.wait_for_timeout(800)
                page.click("button.maybe")
                page.wait_for_selector("#yes, #cable, .state.loading, .fig.v2", timeout=60000)
                if page.query_selector("#yes, #cable") is None:
                    watch(page, "#yes, #cable", fails, name, timeline)
                page.wait_for_timeout(800)
                page.click("#yes" if page.query_selector("#yes") else "#cable")
                t2 = watch(page, ".fig.v2 .check, .fig.v2 .nocable, .state.error", fails, name, timeline)
                t_cable = (t_cable or 0) + (t2 or 0)
                timeline["tapped"] = "Did you mean"
            page.wait_for_timeout(700)
            got = kind_on_screen(page)
            text = page.evaluate("document.body.innerText")
            m = CAPTION.search(text)
            pins = ((int(m[1]), int(m[2])), (int(m[3]), int(m[4]))) if m else None
            last = replies[-1] if replies else {}
            paused = last.get("mode") == "paused"
            if paused:
                pass  # no live answer: the walk records the server's reason (door, why) and checks no pins
            elif want[0] == "map":
                if pins != (want[1], want[2]):
                    fails.append(f"pins on screen {pins}, the maker's tables say {(want[1], want[2])}")
            elif want[0] == "bad ask":
                if "Type the brand and the model" not in text:
                    fails.append("empty boxes: no words that ask for them")
            elif got != want[0] and want[0] != "no answer":
                fails.append(f"the screen shows {got}, the key is {want[0]}")
            if pins and want[0] != "map":
                fails.append(f"a cable {pins} where the key is {want[0]}")
            mm = page.evaluate(MEASURE)
            if mm["sideways"]:
                fails.append("the page scrolls sideways")
            shot = shots / f"walk-{'free-' if free else ''}{n}-{size}.png"
            page.screenshot(path=str(shot), full_page=True)
            rows.append({"n": n, "walk": name, "size": size, "typed": boxes, "screen": got, "pins": pins,
                         "list_s": round(t_list, 1) if t_list else None, "cable_s": round(t_cable, 1) if t_cable else None,
                         "said_after_5s": timeline.get("said_after_5s"), "tapped": timeline.get("tapped"), "dollars": round(meter.total()["dollars"] - spent + sum(host_dollars), 4),
                         "door": last.get("door"), "why": last.get("why"),
                         "result": ("FAIL" if fails else f"paused: {last.get('why')}") if paused else ("pass" if not fails else "FAIL"),
                         "fails": fails, "picture": str(shot)})
            print(n, name, size, rows[-1]["result"], got, pins, rows[-1]["list_s"], rows[-1]["cable_s"],
                  f"${rows[-1]['dollars']:.4f}", fails[:3])
            ctx.close()
        b.close()
    if httpd is not None:
        httpd.shutdown()
    out = saved or ROOT / "results" / "walk" / f"walk-{'free-' if free else ''}{time.strftime('%Y%m%d-%H%M%S')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"walks": rows, "dollars": meter.total()["dollars"]}, indent=1, default=str), encoding="utf-8")
    print(f"All walks: ${meter.total()['dollars'] + (sum(r.get('dollars', 0) for r in rows) if httpd is None else 0):.4f}. Saved {out}")
    if not free:
        host_spent = sum(r["dollars"] for r in rows if "dollars" in r) if httpd is None else 0.0
        if host_spent:  # the host's calls are not in our meter: our test ledger gets them here
            ledger.add({"model": "nvidia/Nemotron-3.5-Super-VL", "dollars": host_spent, "note": f"walk through the host {base}"})
        print("Ledger after:", ledger.line())
    ok = ("pass",) + ((f"paused: {expect}",) if expect else ())
    return 0 if rows and all(r["result"] in ok and not r["fails"] for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
