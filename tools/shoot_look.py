"""Every screen of the app in the new look, $0: computer 1366, phone 390 and 360.

    python tools/shoot_look.py                 docs/screens/look/<screen>-<size>.png and docs/screens/look/checks.json
    python tools/shoot_look.py --only map      one screen
    python tools/shoot_look.py --answers=<key>,<key> --only=saved-1,saved-2 --out=<dir>   chosen saved answers
    python tools/shoot_look.py --out DIR       another folder (the "before" pictures of the old look)

No AI call: the replies are the saved examples, saved practice answers drawn by engine/present.py, and the server's
own first steps that need no call (rows found in code, a pair with no manual). Each picture is measured: sideways
scroll, text under 13 px, targets under 44 px, text contrast under 4.5 to 1, and (on the cable screens) the wires in
the drawing against the answer's pins.
"""
import copy
import json
import os
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["OWN_MANUAL"] = "1"
os.environ.setdefault("LOCAL_DAY_CAP", "10")  # no call is made: the cap only books room

from engine import docs  # noqa: E402
from tools import dev_server  # noqa: E402

MADE = {}  # the made files for the file errors (tools/own_shots.py)
from tools.shoot_first import free_port  # noqa: E402

SIZES = {"1366": (1366, 900), "390": (390, 844), "360": (360, 780)}
PAIR = {"inverter": {"brand": "Brand", "model": "Model"}, "battery": {"brand": "Brand", "model": "Model"}}
NOLIST = {"verdict": "no_list", "text": "No list we have names this pair.",
          "caveat": "No maker says that these two will talk. The cable is only the first step."}

# Measures in the page: the same rules for every screen
MEASURE = r"""() => {
  const vis = e => { const s = getComputedStyle(e), r = e.getBoundingClientRect();
    return s.visibility !== 'hidden' && s.display !== 'none' && r.width > 0 && r.height > 0 && +s.opacity !== 0; };
  const lum = c => { const m = c.match(/[\d.]+/g); if (!m) return null; const [r, g, b, a] = m.map(Number);
    if (a === 0) return null; const f = v => (v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const bg = e => { for (let n = e; n; n = n.parentElement) { const s = getComputedStyle(n);
      if (s.backgroundImage && s.backgroundImage !== 'none' && !/gradient/.test(s.backgroundImage)) return null;
      if (s.backgroundImage && /gradient/.test(s.backgroundImage) && (s.backgroundColor === 'rgba(0, 0, 0, 0)')) {
        const m = s.backgroundImage.match(/rgba?\([^)]*\)|#[0-9a-f]{3,6}/gi); if (m) return lum(m[m.length - 1].startsWith('#') ? 'rgb(11,30,43)' : m[m.length - 1]); }
      const a = (s.backgroundColor.match(/[\d.]+/g) || [])[3];
      if (a === undefined || +a >= 0.5) { const l = lum(s.backgroundColor); if (l !== null) return l; } } return lum('rgb(255,255,255)'); };
  const out = { scroll: document.documentElement.scrollWidth - innerWidth, small: [], low: [], targets: [] };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let t = walker.nextNode(); t; t = walker.nextNode()) {
    const e = t.parentElement; if (!t.textContent.trim() || !vis(e) || e.closest('svg, .symbols, .pname.gone')) continue;
    const s = getComputedStyle(e), px = parseFloat(s.fontSize);
    if (px < 13) out.small.push(`${t.textContent.trim().slice(0, 30)} (${px}px)`);
    const fg = lum(s.color), b = bg(e);
    if (fg !== null && b !== null) { const r = (Math.max(fg, b) + 0.05) / (Math.min(fg, b) + 0.05);
      if (r < 4.5) out.low.push(`${t.textContent.trim().slice(0, 30)} (${r.toFixed(2)})`); }
  }
  for (const e of document.querySelectorAll('button, a[href], input, [tabindex="0"]')) {
    if (!vis(e)) continue; const r = e.getBoundingClientRect();
    if (r.height < 44 || r.width < 44) out.targets.push(`${(e.textContent || e.id || e.tagName).trim().slice(0, 30)} ${Math.round(r.width)}x${Math.round(r.height)}`);
  }
  out.wires = [...document.querySelectorAll('#cableart [data-from]')].map(g => [+g.dataset.from, +g.dataset.to]);
  return out;
}"""


def saved_answers():
    from engine.present import cable_view
    try:  # the practice papers of the private repo; a public copy holds only the app's own examples
        from tools import judge_text_only as jt
        jt.register()
    except ImportError:
        pass
    for folder in ("cable-test", "practice-ports"):
        for f in sorted((ROOT / "results" / folder).glob("*.jsonl")):
            for k, line in enumerate(f.open(encoding="utf-8")):
                r = json.loads(line)
                out = r.get("out")
                if isinstance(out, dict) and out.get("wires_answer"):
                    try:
                        v = cable_view(copy.deepcopy(out), PAIR)
                    except Exception:  # noqa: BLE001  an old answer the screen cannot show
                        continue
                    yield f"{folder}/{f.name}#{k}", r.get("row"), out, v
    for f in sorted((ROOT / "app" / "examples").glob("*.json")):  # the app's two saved examples, last
        if f.name.endswith(".held.json"):
            continue
        out = (json.loads(f.read_text(encoding="utf-8")).get("answer") or {}).get("cable")
        if isinstance(out, dict) and out.get("wires_answer"):
            yield f"examples/{f.name}", None, out, cable_view(copy.deepcopy(out), PAIR)


def answer_reply(v):
    return {"state": "answer", "ask": PAIR, "answer": dict(NOLIST, cable_view=v)}


def fixtures():
    """{screen name: (how, data)}: how is "reply" (shown with the page hook), "post" (sent to the local server, $0),
    "state" (a loading or error box) or "click" (an example button)."""
    from engine.present import cable_view
    try:  # the made own manual screens of the private repo
        from tools import own_cuts
    except ImportError:
        own_cuts = None
    fx = {"first": ("first", None), "loading": ("state", ["loading", "Reading the row and the two manuals. This takes up to a minute."]),
          "error": ("state", ["error", "The server did not answer. Please try again.", True]),
          "limit": ("reply", {"mode": "paused"}),
          "bad-ask": ("reply", {"state": "bad_ask"}),
          "example-map": ("click", "ex1"), "example-silent": ("click", "ex2")}
    want = {"map": None, "silent": None, "unsure": None, "choose_port": None}
    want_all = {"map": []}
    pins = {}
    for key, row, out, v in saved_answers():
        if v["kind"] == "map":
            pins[key] = [(w["a"], w["b"]) for w in v["wires"]]
            d = (out.get("b_port") or {}).get("doc")
            if d and all(d != x for x, _ in want_all["map"]):
                want_all["map"].append((d, copy.deepcopy(out)))
        if v["kind"] == "map" and sorted((w["a"], w["b"]) for w in v["wires"]) == [(4, 5), (5, 4)] and "map-crossed" not in fx:
            fx["map-crossed"] = ("reply", answer_reply(v))
        if v["kind"] == "map" and sorted((w["a"], w["b"]) for w in v["wires"]) == [(1, 5), (2, 4)] and "map-crossed-2" not in fx:
            fx["map-crossed-2"] = ("reply", answer_reply(v))
        for opt in v.get("options") or []:  # a terminal's answer (practice row C7)
            if "not a network plug" in opt.get("label", "") and "not-plug" not in fx:
                fx["not-plug"] = ("reply", answer_reply(opt["view"]))
        if v["kind"] in want and want[v["kind"]] is None and (v["kind"] != "map" or len(v["wires"]) == 2):
            want[v["kind"]] = answer_reply(v)
    for k, r in want.items():
        if r:
            fx[k.replace("_", "-")] = ("reply", r)
    fx["no-port-table"] = ("reply", answer_reply(cable_view({  # a refused port is never shown
        "wires_answer": "unsure", "wires": None, "a_port": None, "manuals": {},
        "unsure": {"side": "a", "doc": "", "page": 34, "port": "Parallel 1", "how": "wrong_port", "text": ""}}, PAIR)))
    if own_cuts:
        fx["two-layouts"] = ("reply", answer_reply(cable_view(own_cuts.c2(), PAIR)))
    maps = [r for r in (want_all.get("map") or [])][:2]
    if len(maps) == 2:
        (d1, o1), (d2, o2) = maps
        fx["choose-paper"] = ("reply", answer_reply(cable_view({
            "wires_answer": "choose_paper", "manuals": {"b": [d1, d2]}, "paper_outs": {d1: o1, d2: o2},
            "paper_choice": {"side": "b", "say": "Which manual is for your battery? Look at the date or version on its cover.",
                             "papers": [{"doc": d1, "date": "2024", "can_h": 4, "can_l": 5}, {"doc": d2, "date": "2025", "can_h": 1, "can_l": 2}]}}, PAIR)))
    fx["picked"] = ("reply-pick", fx.get("choose-port", (None, None))[1])
    keys = next((a.split("=", 1)[1].split(",") for a in sys.argv if a.startswith("--answers=")), [])
    if keys:  # chosen saved answers, by their key from saved_answers(), as saved-1, saved-2 ...
        got = {key: v for key, row, out, v in saved_answers() if key in keys}
        for k, key in enumerate(keys, 1):
            fx[f"saved-{k}"] = ("reply", answer_reply(got[key]))
    acme = {"inverter": {"brand": "Acme", "model": "Q1"}, "battery": {"brand": "Pylontech", "model": "US3000C"}}
    both = {"inverter": {"brand": "Fox ESS", "model": "H1"}, "battery": {"brand": "BSL Battery", "model": "B-LFP48-100E"}}
    fx["no-manual"] = ("own", (acme, None))
    fx["own-reading"] = ("own", (both, "reading"))
    fx["own-second"] = ("own", (both, "second"))
    fx["did-you-mean"] = ("own", ({"inverter": {"brand": "Solis", "model": "Discover HELOIS"},
                                   "battery": {"brand": "BSL Battery", "model": "B-LFP48-100E"}}, None))

    for e in ("big", "notpdf", "password", "pages", "none"):
        fx[f"own-error-{e}"] = ("own", (acme, e))
    fx["confirm"] = ("post", {"inverter": {"brand": "Growatt", "model": "SPF 5000 ES"}, "battery": {"brand": "Pylontech", "model": "US3000C"}})
    fx["not-found"] = ("post", {"inverter": {"brand": "Growatt", "model": "SPF 9999 XY"}, "battery": {"brand": "Pylontech", "model": "US3000C"}})
    fx["confirm-long"] = ("post", {"inverter": {"brand": "Deye", "model": "SUN-6K-SG04LP1-EU"}, "battery": {"brand": "Deye", "model": "SE-G5.1 Pro-B"}})
    # Found in our own test walk: the name question before the rows
    fx["names-swap"] = ("post", {"inverter": {"brand": "Pylontech", "model": "US3000C"}, "battery": {"brand": "Deye", "model": "SUN-6K-SG04LP1-EU"}})
    fx["names-typo"] = ("post", {"inverter": {"brand": "Deye", "model": "SUN-6K-SG04LP1-UE"}, "battery": {"brand": "Pylontec", "model": "US3000C"}})
    return fx, pins


def shoot(page, name, size, how, data, base, outdir):
    page.goto(base)
    page.wait_for_function("() => document.fonts.status === 'loaded'")
    if how == "state":
        page.evaluate("d => CP_TEST.state(...d)", data)
    elif how == "reply":
        page.evaluate("d => CP_TEST.render(d, d.ask || {inverter: {brand: 'Brand', model: 'Model'}, battery: {brand: 'Brand', model: 'Model'}})", data)
    elif how == "click":
        page.click(f"#{data}")
        page.wait_for_selector(".fig.v2")
    elif how == "reply-pick":
        page.evaluate("d => CP_TEST.render(d, d.ask)", data)
        page.click("[data-pick='0']")
    elif how == "own":
        pair, step = data
        page.fill("#ib", pair["inverter"]["brand"]); page.fill("#im", pair["inverter"]["model"])
        page.fill("#bb", pair["battery"]["brand"]); page.fill("#bm", pair["battery"]["model"])
        page.click("#go")
        page.wait_for_selector("#cable, #own", timeout=120000)
        if page.query_selector("#yes"):
            page.click("#yes")
        elif page.query_selector("#cable"):
            page.click("#cable")
        page.wait_for_selector("#own", timeout=120000)
        if step == "reading":
            page.set_input_files("#ownfile", str(docs.doc_path("growatt-spf-3500-5000-es")))
            page.wait_for_function("() => /Reading your file: page [3-9]/.test(document.body.innerText)", timeout=120000)
        elif step == "second":
            page.set_input_files("#ownfile", str(docs.doc_path("growatt-spf-3500-5000-es")))
            page.wait_for_function("() => document.querySelector('#own') && document.querySelector('#own').dataset.side === 'battery'", timeout=300000)
        elif step == "same":
            f = str(docs.doc_path("growatt-spf-3500-5000-es"))
            page.set_input_files("#ownfile", f)
            page.wait_for_function("() => document.querySelector('#own') && document.querySelector('#own').dataset.side === 'battery'", timeout=300000)
            page.set_input_files("#ownfile", f)
            page.wait_for_selector("#own .err", timeout=300000)
        elif step:
            page.set_input_files("#ownfile", str(MADE[step]))
            page.wait_for_selector("#own .err", timeout=300000)
    elif how == "post":
        page.fill("#ib", data["inverter"]["brand"]); page.fill("#im", data["inverter"]["model"])
        page.fill("#bb", data["battery"]["brand"]); page.fill("#bm", data["battery"]["model"])
        page.click("#go")
        page.wait_for_selector("#yes, #cable, #own, .fig.v2, .state.error, .notfound, #fix, #keep", timeout=120000)
    page.wait_for_timeout(400)
    m = page.evaluate(MEASURE)
    path = outdir / f"{name}-{size}.png"
    page.screenshot(path=str(path), full_page=True)
    return path, m


def wires():
    """Every saved cable answer drawn, its wires read back from the SVG: prints {"checked": n, "wrong": [...]}."""
    maps = [(key, v) for key, _row, _out, v in saved_answers() if v["kind"] == "map"]
    dev_server.SERVER = dev_server.make_server()
    port = free_port()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), dev_server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    from playwright.sync_api import sync_playwright
    wrong, sets, unnamed = [], set(), []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            page.goto(f"http://127.0.0.1:{port}/")
            for key, v in maps:
                page.evaluate("d => CP_TEST.render(d, d.ask)", answer_reply(v))
                drawn = sorted(map(tuple, page.evaluate(
                    "() => [...document.querySelectorAll('#cableart [data-from]')].map(g => [+g.dataset.from, +g.dataset.to])")))
                names = page.evaluate("() => ({a: [...document.querySelectorAll('#aname .pname')].map(e => e.textContent),"
                                      " b: [...document.querySelectorAll('#bname .pname')].map(e => e.textContent)})")
                for w in v["wires"]:  # a wired pin always shows its signal name
                    for end in ("a", "b"):
                        if "CAN" not in names[end][w[end] - 1].upper():
                            unnamed.append({"answer": key, "end": end, "pin": w[end], "name": names[end][w[end] - 1]})
                want = sorted((w["a"], w["b"]) for w in v["wires"])
                sets.add(tuple(want))
                if drawn != want:
                    wrong.append({"answer": key, "drawn": drawn, "pins": want})
            browser.close()
    finally:
        httpd.shutdown()
    print(json.dumps({"checked": len(maps), "pin_sets": len(sets), "wrong": wrong, "unnamed": unnamed}))


def main():
    if "--wires" in sys.argv:
        return wires()
    only = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--only=")), None)
    outdir = Path(next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--out=")), ROOT / "docs" / "screens" / "look"))
    outdir.mkdir(parents=True, exist_ok=True)
    from engine import cable
    held = dict(cable.COVERS)
    fx, _ = fixtures()
    cable.COVERS.clear()  # the fixtures borrow tools/cable_test.py, which keeps only its own manuals; the live server holds all
    cable.COVERS.update(held)
    import tempfile
    try:  # the file errors of the own manual way, only in the private repo
        from tools import own_shots
        MADE.update(own_shots.files(Path(tempfile.mkdtemp(prefix="look-files-"))))
    except ImportError:
        pass
    app = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--app=")), None)
    if app:  # the old look, from a copy of another branch's app folder
        dev_server.APP = Path(app)
    dev_server.SERVER = dev_server.make_server()
    port = free_port()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), dev_server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}/"
    from playwright.sync_api import sync_playwright
    report, errors = {}, []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
            for name, (how, data) in fx.items():
                if only and name not in only.split(","):
                    continue
                for size, (w, h) in SIZES.items():
                    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
                    page = ctx.new_page()
                    page.on("pageerror", lambda e, n=name: errors.append(f"{n}: {e}"))
                    try:
                        path, m = shoot(page, name, size, how, data, base, outdir)
                        report[f"{name}-{size}"] = m
                        print(name, size, "scroll", m["scroll"], "small", len(m["small"]), "low", len(m["low"]),
                              "targets", len(m["targets"]), "wires", m["wires"])
                    except Exception as e:  # noqa: BLE001  a screen that does not come: written down, the rest go on
                        report[f"{name}-{size}"] = {"error": str(e)[:300]}
                        print(name, size, "ERROR", str(e)[:200])
                    ctx.close()
            browser.close()
    finally:
        httpd.shutdown()
    old = outdir / "checks.json"
    if only and old.exists():
        report = {**json.loads(old.read_text(encoding="utf-8"))["screens"], **report}
    (outdir / "checks.json").write_text(json.dumps({"screens": report, "script_errors": errors}, indent=1), encoding="utf-8")
    print("script errors:", errors or "none")


if __name__ == "__main__":
    main()
