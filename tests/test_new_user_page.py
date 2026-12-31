"""Found by a new user: what the page shows. One headless browser for all of them."""
import json
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from engine import confirm
from engine.serve import ROW_FIELDS
from tools import dev_server
from tools.first_test import lists_for
from tools.shoot_first import free_port

playwright = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]
VD = {"id": "web", "inverter": {"brand": "Victron", "model": "MultiPlus-II 48/5000"},
      "battery": {"brand": "Deye", "model": "SE-G5.1 Pro-B"}}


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


def confirm_res(pair):
    found = confirm.find_rows(pair, lists_for(pair))
    return {"mode": "confirm", "state": "confirm_name", "question": "Is this your inverter?", "meta": found["meta"],
            "rows": [{k: r.get(k) for k in ROW_FIELDS} for r in found["rows"]]}


def test_the_phone_row_shows_the_brand(site):  # item 1
    b, url = site
    pg = b.new_page(viewport={"width": 390, "height": 844})
    pg.goto(url)
    pg.evaluate("([r, a]) => CP_TEST.render(r, a)", [confirm_res(VD), VD])
    seen = pg.evaluate("() => [...document.querySelectorAll('#out .rowcut .cols')].filter(e => e.offsetParent).map(e => e.innerText).join(' ')")
    pg.close()
    assert "Victron" in seen


def test_the_empty_box_message_is_on_the_phone_screen(site):  # item 5
    b, url = site
    pg = b.new_page(viewport={"width": 390, "height": 844})
    pg.goto(url)
    pg.click("#go")
    pg.wait_for_selector("#askerr:not([hidden])")
    pg.wait_for_timeout(400)
    box = pg.evaluate("() => { const r = document.getElementById('askerr').getBoundingClientRect(); return [r.top, r.bottom, innerHeight]; }")
    pg.close()
    assert box[0] >= 0 and box[1] <= box[2], box


def test_the_cable_button_does_not_promise_a_cable(site):  # item 6
    b, url = site
    pg = b.new_page(viewport={"width": 1366, "height": 900})
    pg.goto(url)
    res = {"mode": "confirm", "state": "not_found", "text": "We did not find your inverter on these lists.", "side": "inverter",
           "cable_question": True, "pages": {}, "rows": [], "meta": {}}
    pg.evaluate("([r, a]) => CP_TEST.render(r, a)", [res, VD])
    words = pg.inner_text("#cable")
    res["cable_question"] = False
    pg.evaluate("([r, a]) => CP_TEST.render(r, a)", [res, VD])
    gone = pg.query_selector("#cable") is None
    pg.close()
    assert words == "See what the two manuals say" and gone


def test_the_row_setting_says_the_row_does_not_say_where(site):  # item 9
    b, url = site
    pg = b.new_page(viewport={"width": 1366, "height": 900})
    pg.goto(url)
    pg.evaluate("d => CP_TEST.render(d, d.ask)", json.loads((ROOT / "app" / "examples" / "victron-deye.json").read_text(encoding="utf-8")))
    pg.wait_for_selector(".fig.v2")
    text = pg.inner_text(".settings-note")
    pg.close()
    assert "Battery Setup: 0" in text and "The row does not say where to set it." in text


def test_the_colours_are_an_example_and_the_notes_promise_holds(site):  # items 13 and 14
    b, url = site
    pg = b.new_page(viewport={"width": 1366, "height": 900})
    pg.goto(url)
    pg.evaluate("d => CP_TEST.render(d, d.ask)", json.loads((ROOT / "app" / "examples" / "victron-deye.json").read_text(encoding="utf-8")))
    pg.wait_for_selector(".fig.v2")
    body = pg.inner_text("#out")
    pg.evaluate("([r, a]) => CP_TEST.render(r, a)", [confirm_res(VD), VD])
    nxt = pg.inner_text(".next")
    pg.close()
    assert body.count("The pin numbers count. The colours in the drawing are only an example.") == 1
    assert nxt == "Next: what this row says about your battery, and any note of the list that limits this pair."
