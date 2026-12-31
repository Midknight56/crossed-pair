"""The first screen: every state on phones and computers, measured, plus the
play-through of a new person. Headless (no window), local test server, saved real replies, no paid call ($0).

    python tools/shoot_first.py

Pictures: docs/screens/first-<state>-<size>.png. It prints one line of measures per picture and exits 1 when a
measure fails or the page logs a script error.
"""
import json
import socket
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import dev_server  # noqa: E402

OUT = ROOT / "docs" / "screens"
SIZES = {"desktop900": (1366, 900), "desktop768": (1366, 768), "phone390": (390, 844), "phone360": (360, 640)}
TAB_ORDER = ["ib", "im", "bb", "bm", "go", "ex1", "ex2"]

INSIDE = """() => {
  const out = [];
  for (const card of document.querySelectorAll('.fig, .first .panel, .state, .blocks .panel')) {
    const c = card.getBoundingClientRect(); if (!c.width) continue;
    for (const el of card.querySelectorAll('*')) {
      if (el.closest('svg') && el.tagName !== 'svg') continue;
      if (el.parentElement && el.parentElement.closest('.pan')) continue;  // inside a box that pans sideways itself
      const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue;
      if (r.left < c.left + 12 - 0.5 || r.right > c.right - 12 + 0.5)
        out.push((card.className + ' > ' + el.tagName + ' ' + (el.id || el.className || '')).slice(0, 70) + ' ' + Math.round(r.left - c.left) + '/' + Math.round(c.right - r.right));
    }
  }
  return out;
}"""

MEASURE = """() => {
  const vis = el => { const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const small = [];
  for (const el of document.querySelectorAll('body *')) {
    if (!vis(el) || el.closest('svg') || ![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const f = parseFloat(getComputedStyle(el).fontSize); if (f < 11) small.push(el.tagName + ' ' + f + ' ' + el.textContent.trim().slice(0, 20));
  }
  for (const t of document.querySelectorAll('svg text')) {
    if (!vis(t) || !t.textContent.trim()) continue;
    const m = t.ownerSVGElement.getScreenCTM(), f = parseFloat(t.getAttribute('font-size')) * (m ? m.a : 1);
    if (f < 11) small.push('svg ' + f.toFixed(1) + ' ' + t.textContent);
  }
  const lowBtn = [...document.querySelectorAll('button, input')].filter(vis).filter(b => b.getBoundingClientRect().height < 44)
    .map(b => b.id || b.textContent.trim().slice(0, 20));
  const box = id => { const e = document.getElementById(id); if (!e || !vis(e)) return null; const r = e.getBoundingClientRect();
    return { top: Math.round(r.top + scrollY), bottom: Math.round(r.bottom + scrollY) }; };
  const firstInput = document.getElementById('ib');
  return { sideways: document.documentElement.scrollWidth > innerWidth, small, lowBtn,
    two: (() => { const e = document.querySelector('.first .two'); if (!e || !vis(e)) return null; const r = e.getBoundingClientRect(); return { top: Math.round(r.top + scrollY), bottom: Math.round(r.bottom + scrollY) }; })(),
    lead_bottom: (() => { const e = document.querySelector('.first .top'); return e && vis(e) ? Math.round(e.getBoundingClientRect().bottom + scrollY) : null; })(),
    ask: box('ask'), go: box('go'), ready: box('ready'), first_row: firstInput && vis(firstInput) ? Math.round(firstInput.getBoundingClientRect().bottom + scrollY) : null };
}"""


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def check_first(size, m):
    w, h = SIZES[size]
    bad = []
    if m["sideways"]:
        bad.append("sideways scroll")
    if m["small"]:
        bad.append(f"letters under 11 px: {m['small'][:4]}")
    if m["lowBtn"]:
        bad.append(f"buttons under 44 px: {m['lowBtn']}")
    if size == "desktop900" and m["ready"]["bottom"] > h:
        bad.append(f"the form and examples end at {m['ready']['bottom']} px, over {h}")
    if size == "desktop900" and m["ask"]["bottom"] > h:
        bad.append(f"the form ends at {m['ask']['bottom']} px, over {h}")
    if size == "desktop768" and (m["two"]["bottom"] > h or m["first_row"] > h):
        bad.append(f"cards end {m['two']['bottom']}, first form row {m['first_row']}, over {h}")
    if size.startswith("phone") and not (m["lead_bottom"] <= m["two"]["top"] < m["ask"]["top"]):
        bad.append("the cards are not the first thing under the heading")
    return bad


def main():
    dev_server.register()
    dev_server.SERVER = dev_server.make_server()
    port = free_port()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), dev_server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}/"
    OUT.mkdir(parents=True, exist_ok=True)
    fails, errors = [], []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--mute-audio"])
        for size, (w, h) in SIZES.items():
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            page = ctx.new_page()
            page.on("pageerror", lambda e, s=size: errors.append(f"{s}: {e}"))
            quiet = {"on": False}  # the error state aborts its own request on purpose
            page.on("console", lambda msg, s=size: msg.type == "error" and not quiet["on"] and errors.append(f"{s}: console {msg.text}"))

            def shot(state, full=True, measure=None):
                page.wait_for_timeout(350)
                bad = page.evaluate(INSIDE)
                if bad:
                    fails.append(f"{size} {state}: past its card or under 12 px inside: {bad[:3]} ({len(bad)} in all)")
                f = OUT / f"first-{state}-{size}.png"
                page.screenshot(path=str(f), full_page=full)
                print(state, size, json.dumps(measure) if measure is not None else "", flush=True)
                return f

            # 1 the first screen, measured; the keyboard order
            page.goto(base)
            page.wait_for_function("document.querySelector('#p1 svg.wires-over') !== null")
            page.evaluate("document.fonts.ready")
            m = page.evaluate(MEASURE)
            for bad in check_first(size, m):
                fails.append(f"{size} first: {bad}")
            shot("start", full=False, measure={k: m[k] for k in ("two", "ask", "ready", "first_row")})
            shot("start-full")
            page.mouse.click(2, 2)
            order = []
            for _ in TAB_ORDER:
                page.keyboard.press("Tab")
                order.append(page.evaluate("document.activeElement.id"))
            if order != TAB_ORDER:
                fails.append(f"{size} keyboard order {order}")
            labels = page.evaluate("[...document.querySelectorAll('input')].map(i => i.labels.length && i.labels[0].textContent.trim())")
            if not all(labels):
                fails.append(f"{size} a field with no label")

            # 2 loading: the request waits until the picture is taken
            hold = {"go": False}
            page.route("**/api/answer", lambda r: None if not hold["go"] else r.continue_())
            for k, v in (("ib", "Victron Energy"), ("im", "Cerbo GX"), ("bb", "Pylontech"), ("bm", "US3000C")):
                page.fill(f"#{k}", v)
            page.click("#go")
            page.wait_for_selector(".state.loading")
            shot("loading")
            page.unroute("**/api/answer")
            # 3 error: the server does not answer
            page.goto(base)
            page.route("**/api/answer", lambda r: r.abort())
            quiet["on"] = True
            for k, v in (("ib", "Victron Energy"), ("im", "Cerbo GX"), ("bb", "Pylontech"), ("bm", "US3000C")):
                page.fill(f"#{k}", v)
            page.click("#go")
            page.wait_for_selector(".state.error")
            shot("error")
            page.click("#again")
            page.wait_for_selector("#first:not(.hidden)")
            page.unroute("**/api/answer")
            quiet["on"] = False

            # 4 the play-through of a new person: read, fill in, step 1, the answer (cables held), Change, back
            page.goto(base)
            for k, v in (("ib", "Victron Energy"), ("im", "Cerbo GX"), ("bb", "Pylontech"), ("bm", "US3000C")):
                page.fill(f"#{k}", v)
            page.click("#go")
            page.wait_for_selector("#yes, .fig.silent, .fig.other", timeout=60000)
            shot("step1")
            if page.query_selector("#yes"):
                page.click("#yes")
            elif page.query_selector("#cable"):  # no list names this pair: the cable question only
                page.click("#cable")
            page.wait_for_selector(".fig.v2", timeout=120000)
            m = page.evaluate(MEASURE)
            if m["sideways"] or m["small"]:
                fails.append(f"{size} answer: {m['sideways'] and 'sideways'} {m['small'][:3]}")
            from engine import present
            held = page.query_selector(".held") is not None
            if held == present.CABLES_SHOWN:  # held only while the switch is off
                fails.append(f"{size} answer: held is {held} while CABLES_SHOWN is {present.CABLES_SHOWN}")
            shot("answer" if present.CABLES_SHOWN else "answer-held")
            page.click("#change")
            page.wait_for_selector("#first:not(.hidden)")
            if page.evaluate("document.getElementById('im').value") != "Cerbo GX":
                fails.append(f"{size} Change lost the typed model")
            shot("changed", full=False)

            # 5 we have no manual for this model
            page.goto(base)
            for k, v in (("ib", "Easun"), ("im", "ISolar SMG II 5.5KW"), ("bb", "Pylontech"), ("bm", "US5000")):
                page.fill(f"#{k}", v)
            page.click("#go")
            page.wait_for_selector("#cable", timeout=60000)
            page.click("#cable")
            page.wait_for_selector(".fig.v2 .nocable", timeout=60000)
            shot("no-manual")

            # 6 the two finished examples (held copies while cables are held)
            for ex in ("ex1", "ex2"):
                page.goto(base)
                page.wait_for_function("document.querySelector('#p1 svg.wires-over') !== null")
                page.click(f"#{ex}")
                page.wait_for_selector(".fig.v2")
                shot(f"example-{ex[-1]}")
            ctx.close()
        b.close()
    httpd.shutdown()
    for e in errors:
        fails.append("script error: " + e)
    print("FAILS:" if fails else "ALL MEASURES HOLD, no script error.")
    for f in fails:
        print(" -", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
