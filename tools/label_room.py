"""Every pin name on the plug drawing must fit its room, and two
shown neighbours keep at least 6 px between their letters. Each saved answer (and each port choice's answer) is shown
at 1920, 1366, 390 and 360 wide with the page's own hook, and every shown name is measured: its text width against its
box, and the gap from its letters to the next shown name's letters. Exits 1 on a cut name or a gap under 6 px.

    python tools/label_room.py
"""
import json
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

MEASURE = """() => {
  const out = [];
  for (const row of ['#aname', '#bname']) {
    const shown = [...document.querySelectorAll(row + ' .pname')].filter(n => n.textContent.trim()
      && !n.classList.contains('gone'));
    shown.forEach(n => { if (n.scrollWidth > n.clientWidth + 1 || n.scrollHeight > n.clientHeight + 1)
      out.push({why: 'cut', t: n.textContent, w: n.scrollWidth, room: n.clientWidth}); });
    const ink = n => { const r = document.createRange(); r.selectNodeContents(n); const b = r.getBoundingClientRect();
      const box = n.getBoundingClientRect(); return {l: Math.max(b.left, box.left), r: Math.min(b.right, box.right)}; };
    for (let i = 0; i + 1 < shown.length; i++) {
      const a = shown[i], b = shown[i + 1];
      if (b.getBoundingClientRect().left - a.getBoundingClientRect().right > 40) continue;  // not neighbours
      const gap = ink(b).l - ink(a).r;
      if (gap < 6) out.push({why: 'gap', t: a.textContent + ' | ' + b.textContent, gap: Math.round(gap * 10) / 10});
    }
  }
  return out; }"""


def views():
    from tools.shoot_look import saved_answers
    for key, row, out, v in saved_answers():
        for k, vv in enumerate([v] + [o["view"] for o in v.get("options") or [] if o.get("view")]):
            if vv.get("a") and vv.get("b"):
                yield f"{key}" + (f" option {k}" if k else ""), vv


def main():
    from tools import dev_server
    from tools.shoot_first import free_port
    from tools.shoot_look import answer_reply
    dev_server.SERVER = dev_server.make_server()
    port = free_port()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), dev_server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    from playwright.sync_api import sync_playwright
    cut, seen = [], 0
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch(headless=True, args=["--mute-audio"])
            for w, h in ((1920, 1080), (1366, 768), (390, 844), (360, 780)):
                page = br.new_context(viewport={"width": w, "height": h}).new_page()
                page.goto(f"http://127.0.0.1:{port}/")
                page.wait_for_function("() => document.fonts.status === 'loaded' && window.CP_TEST")
                for key, v in views():
                    data = answer_reply(v)
                    page.evaluate("d => CP_TEST.render(d, d.ask)", data)
                    page.wait_for_timeout(30)
                    seen += 1
                    for x in page.evaluate(MEASURE):
                        cut.append({"width": w, "answer": key, **x})
                page.context.close()
            br.close()
    finally:
        httpd.shutdown()
    names = sorted({(c["width"], c["why"], c["t"]) for c in cut})
    print(json.dumps({"shown": seen, "cut": len(cut), "names": names, "first": cut[:8]}, indent=1))
    return 1 if cut else 0


if __name__ == "__main__":
    sys.exit(main())
