"""Found in our own test walk: the browser's Back goes one step back in the app and the typed words stay; "(code check)"
is never on the screen."""
import json
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from tools import dev_server
from tools.shoot_first import free_port

playwright = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]
ASK = {"inverter": {"brand": "Growatt", "model": "SPF 5000 ES"}, "battery": {"brand": "Pylontech", "model": "US3000C"}}


@pytest.fixture(scope="module")
def site():
    dev_server.SERVER = dev_server.make_server()
    httpd = ThreadingHTTPServer(("127.0.0.1", free_port()), dev_server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with playwright.sync_playwright() as p:
        try:
            b = p.chromium.launch(headless=True, args=["--mute-audio"])
        except Exception as e:  # no browser installed on this copy
            pytest.skip(f"no headless chromium: {e}")
        yield b, f"http://127.0.0.1:{httpd.server_address[1]}/"
        b.close()
    httpd.shutdown()


def test_back_goes_one_step_back_and_the_typed_words_stay(site):
    b, base = site
    page = b.new_page()
    page.goto(base)
    page.fill("#ib", ASK["inverter"]["brand"]); page.fill("#im", ASK["inverter"]["model"])
    page.fill("#bb", ASK["battery"]["brand"]); page.fill("#bm", ASK["battery"]["model"])
    page.click("#go")
    page.wait_for_selector("#yes")  # the row question
    page.evaluate("d => CP_TEST.render(d)", json.loads((ROOT / "app" / "examples" / "victron-deye.json").read_text(encoding="utf-8")))
    page.wait_for_selector(".fig.v2")  # an answer
    page.go_back()
    page.wait_for_selector("#yes")  # back on the row question
    page.go_back()
    page.wait_for_selector("#ask:not(.hidden)")  # back on the form
    assert page.input_value("#im") == "SPF 5000 ES" and page.input_value("#bm") == "US3000C"
    page.close()


def test_code_check_is_never_on_the_screen(site):
    b, base = site
    page = b.new_page()
    page.goto(base)
    for name in ("victron-deye.json", "victron-deye.held.json"):
        page.evaluate("d => CP_TEST.render(d)", json.loads((ROOT / "app" / "examples" / name).read_text(encoding="utf-8")))
        page.wait_for_selector(".fig.v2")
        assert "code check" not in page.inner_text("body").lower()
    page.evaluate("d => CP_TEST.render(d, d.ask)", {"mode": "confirm", "state": "not_found", "rows": [], "meta": {}, "pages": {},
                                                     "text": "This row does not name your battery (code check)", "ask": ASK})
    assert "This row does not name your battery" in page.inner_text("body")
    assert "code check" not in page.inner_text("body").lower()
    page.close()


def test_a_split_row_shows_whole_columns_and_its_printed_piece(site):
    """A9: the two row pieces stack, one under the other, each whole inside its frame; the words beside the row
    name the printed piece, not the whole 709 letter cell."""
    b, base = site
    if not (ROOT / "data" / "raw" / "cuts" / "row2-deye-0002-7b3a4374d3-part1.png").exists():
        pytest.skip("the row cuts are made on the PC (data/raw is not public)")
    page = b.new_page(viewport={"width": 1280, "height": 900})  # the size of a common laptop screen
    page.goto(base)
    res = json.loads((ROOT / "app" / "examples" / "victron-deye.json").read_text(encoding="utf-8"))
    cell = json.loads((ROOT / "tests" / "data" / "deye-0002-row1-cell.json").read_text(encoding="utf-8"))["cell"]
    res["answer"]["row_view"].update({
        "picture": "/cuts/row2-deye-0002-7b3a4374d3.png", "letter_px": 20.9,
        "picture_parts": ["/cuts/row2-deye-0002-7b3a4374d3-part1.png", "/cuts/row2-deye-0002-7b3a4374d3-part2.png"],
        "printed": "SUN-6K-SG04LP1-EU", "cell_printed": cell, "item": "SUN-3/3.6/5/6K-SG04LP1-EU"})
    page.evaluate("d => CP_TEST.render(d)", res)
    page.wait_for_selector(".bigrow img.whole", state="attached")
    page.wait_for_function("() => [...document.querySelectorAll('.bigrow img')].every(i => i.complete)")
    page.evaluate("() => window.dispatchEvent(new Event('resize'))")
    page.wait_for_timeout(300)
    boxes = page.evaluate("""() => { const f = document.querySelector('.bigrow .paper-frame').getBoundingClientRect();
      return [...document.querySelectorAll('.bigrow img')].filter(i => getComputedStyle(i).display !== 'none')
        .map(i => { const r = i.getBoundingClientRect(); return [r.left - f.left, f.right - r.right]; }); }""")
    assert page.evaluate("() => document.querySelector('.bigrow').classList.contains('split')")
    assert len(boxes) == 2 and all(l >= 0 and r >= 0 for l, r in boxes), boxes
    words = page.inner_text(".maker-row .names2")
    assert "SUN-3/3.6/5/6K-SG04LP1-EU" in words and "SUN-14/15/16/18/20K" not in words
    page.close()


def test_a_row_with_no_picture_shows_labelled_cells(site):
    """A12: no raw text with "|" between cells."""
    b, base = site
    page = b.new_page()
    page.goto(base)
    res = json.loads((ROOT / "app" / "examples" / "victron-deye.json").read_text(encoding="utf-8"))
    res["answer"]["row_view"] = {"cells": [["Brand", "PYLON"], ["Model", "US2000B/US3000C"], ["RS485 or CAN", "CAN"],
                                           ["Inverter Setup", "00"]], "list": "A list", "page": 3}
    page.evaluate("d => CP_TEST.render(d)", res)
    page.wait_for_selector(".maker-row")
    text = page.inner_text(".maker-row")
    assert "|" not in text
    assert page.evaluate("() => [...document.querySelectorAll('.maker-row th')].map(e => e.textContent)") == \
        ["Brand", "Model", "RS485 or CAN", "Inverter Setup"]
    page.close()


def test_a_name_suggestion_stays_readable_under_the_mouse(site):
    """The name check's buttons (class "action main maybe"): .action:hover made the ground light yellow under yellow
    words (seen on the 360 picture, contrast under 4.5)."""
    b, base = site
    page = b.new_page()
    page.goto(base)
    page.evaluate("""() => { const d = document.createElement('div'); d.className = 'answer-copy';
        d.innerHTML = '<button type="button" class="action main maybe" id="mb">Brand Model</button>';
        document.body.prepend(d); }""")
    page.hover("#mb")
    page.wait_for_timeout(300)
    ratio = page.evaluate("""() => {
        const lum = c => { const v = c.match(/[\\d.]+/g).slice(0, 3).map(x => { x = x / 255;
            return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); });
            return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
        const e = document.getElementById('mb'), s = getComputedStyle(e);
        let bg = s.backgroundColor, p = e;
        while (/rgba\\(.*, 0\\)|transparent/.test(bg) && p.parentElement) { p = p.parentElement; bg = getComputedStyle(p).backgroundColor; }
        if (/rgba\\(.*, 0\\)|transparent/.test(bg)) bg = 'rgb(11, 30, 43)';  // the page's night ground
        const a = lum(s.color), g = lum(bg);
        return (Math.max(a, g) + 0.05) / (Math.min(a, g) + 0.05); }""")
    assert ratio >= 4.5, ratio
    page.close()


def test_the_swap_screen_keeps_each_model_name_on_one_line(site):
    """Found in our own test walk: on a 360 phone the swap screen broke "Deye SUN-6K-SG04LP1-" / "EU" over two lines."""
    b, base = site
    page = b.new_page(viewport={"width": 360, "height": 780})
    page.goto(base)
    page.fill("#ib", "Pylontech"); page.fill("#im", "US3000C")
    page.fill("#bb", "Deye"); page.fill("#bm", "SUN-6K-SG04LP1-EU")
    page.click("#go")
    page.wait_for_selector("#swap")
    lines = page.evaluate("""() => { const p = document.querySelector('.names .lead');
        const out = {}; for (const m of ['US3000C', 'SUN-6K-SG04LP1-EU']) {
          const w = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
          for (let n; (n = w.nextNode());) { const i = n.nodeValue.indexOf(m); if (i < 0) continue;
            const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + m.length);
            out[m] = new Set([...r.getClientRects()].map(x => Math.round(x.top))).size; } }
        return out; }""")
    assert lines == {"US3000C": 1, "SUN-6K-SG04LP1-EU": 1}, lines
    page.close()


def test_a_page_number_never_breaks_from_its_word(site):
    """Found in our own test walk: the row question's source line broke "page" / "1" over two lines (gallery 07, 1440 wide,
    where the names were 3 letters longer). So every "page N" sits in a part that never breaks."""
    b, base = site
    page = b.new_page(viewport={"width": 1440, "height": 960})
    page.goto(base)
    page.fill("#ib", "Victron Energy"); page.fill("#im", "MultiPlus-II 48/5000")
    page.fill("#bb", "Deye"); page.fill("#bm", "SE-G5.1 Pro-B")
    page.click("#go")
    page.wait_for_selector("#yes")
    bad = page.evaluate("""() => { const bad = [];
        const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        for (let n; (n = w.nextNode());) { const re = /pages? \\d+/g; let m;
          while ((m = re.exec(n.nodeValue))) { const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
            if (new Set([...r.getClientRects()].map(x => Math.round(x.top))).size > 1
                || getComputedStyle(n.parentElement).whiteSpace !== 'nowrap') bad.push(m[0]); } }
        return bad; }""")
    assert bad == [], bad
    page.close()
