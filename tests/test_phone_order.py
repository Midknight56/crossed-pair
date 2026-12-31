"""Found in our own test walk: on a phone the question comes first, then its buttons (the old "not found" screen put the buttons
and the page list above the heading)."""
import threading
from http.server import ThreadingHTTPServer

import pytest

from tools import dev_server
from tools.shoot_first import free_port

playwright = pytest.importorskip("playwright.sync_api")
ASK = {"inverter": {"brand": "Deye", "model": "SUN-6K-SG04LP1-UE"}, "battery": {"brand": "Pylontec", "model": "US3000C"}}
REPLIES = {
    "names": {"mode": "confirm", "state": "check_names", "swap": False, "maybe": [
        {"side": "inverter", "brand": "Deye", "model": "SUN-6K-SG04LP1-EU"},
        {"side": "battery", "brand": "Pylontech", "model": "US3000C"}]},
    "not_found": {"mode": "confirm", "state": "not_found", "text": "We did not find your inverter on this list.",
                  "cable_question": True, "rows": [], "meta": {}, "pages": {"pylontech-2.38": [6, 8]}},
}


@pytest.fixture(scope="module")
def page():
    dev_server.SERVER = dev_server.make_server()
    httpd = ThreadingHTTPServer(("127.0.0.1", free_port()), dev_server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with playwright.sync_playwright() as p:
        try:
            b = p.chromium.launch(headless=True, args=["--mute-audio"])
        except Exception as e:  # no browser installed on this copy
            pytest.skip(f"no headless chromium: {e}")
        pg = b.new_page(viewport={"width": 390, "height": 844})
        pg.goto(f"http://127.0.0.1:{httpd.server_address[1]}/")
        yield pg
        b.close()
    httpd.shutdown()


@pytest.mark.parametrize("name", sorted(REPLIES))
def test_the_heading_comes_before_the_buttons_on_a_phone(page, name):
    page.evaluate("([r, a]) => CP_TEST.render(r, a)", [REPLIES[name], ASK])
    top = page.evaluate("""() => {
      const h = document.querySelector('#out h1').getBoundingClientRect().top;
      const b = Math.min(...[...document.querySelectorAll('#out .btns button')].map(e => e.getBoundingClientRect().top));
      const p = document.querySelector('#out .pages-box'); return [h, b, p ? p.getBoundingClientRect().top : 1e9]; }""")
    assert top[0] < top[1], f"heading at {top[0]}, first button at {top[1]}"
    assert top[1] < top[2], "the page list comes after the buttons"
