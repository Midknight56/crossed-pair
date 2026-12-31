"""Found in the fourth outside check: on a phone, "Is this your inverter?" showed the model cell alone, while the caption
over it said "Columns: Inverter Brand · Inverter Type". The Brand column is not in that picture. The phone caption now
names only the column the picture shows."""
import threading
from http.server import ThreadingHTTPServer

import pytest

from engine import confirm
from engine.serve import ROW_FIELDS
from tools import dev_server
from tools.first_test import lists_for
from tools.shoot_first import free_port

PAIR = {"id": "web", "inverter": {"brand": "Growatt", "model": "SPF 5000 ES"},
        "battery": {"brand": "Pylontech", "model": "US3000C"}}
playwright = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def browser():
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


def shown_caption(browser, width):
    b, url = browser
    pg = b.new_page(viewport={"width": width, "height": 844})
    pg.goto(url)
    found = confirm.find_rows(PAIR, lists_for(PAIR))
    res = {"mode": "confirm", "state": "confirm_name", "question": "Is this your inverter?", "meta": found["meta"],
           "rows": [{k: r.get(k) for k in ROW_FIELDS} for r in found["rows"]]}
    pg.evaluate("([r, a]) => CP_TEST.render(r, a)", [res, PAIR])
    texts = pg.evaluate("() => [...document.querySelectorAll('#out .cols')].filter(e => e.offsetParent).map(e => e.innerText)")
    pg.close()
    return texts


def test_the_phone_caption_names_only_the_column_in_the_picture(browser):
    assert shown_caption(browser, 390) == ["Column: Inverter Type · Inverter Brand: Growatt"]  # the brand as words (found by a new user)


def test_the_computer_picture_shows_both_columns_and_keeps_its_caption(browser):
    assert shown_caption(browser, 1366) == ["Columns: Inverter Brand · Inverter Type"]
