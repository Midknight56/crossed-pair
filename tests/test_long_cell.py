"""Found in our own test walk: a long cell of a maker's list is not a wall of names. The row question shows the printed piece
that matches and names the list; the whole cell waits behind "Show the whole cell"; on a phone Yes and No are on the
first screen."""
import threading
from http.server import ThreadingHTTPServer

import pytest

from engine import confirm, rows
from engine.serve import ROW_FIELDS
from tools import dev_server
from tools.first_test import lists_for
from tools.shoot_first import free_port

DEYE_DEYE = {"id": "web", "inverter": {"brand": "Deye", "model": "SUN-6K-SG04LP1-EU"},
             "battery": {"brand": "Deye", "model": "SE-G5.1 Pro-B"}}


def _long_row():
    return next(r for r in confirm.find_rows(DEYE_DEYE, lists_for(DEYE_DEYE))["rows"] if r["doc"] == "deye-0002")


def test_the_row_carries_the_printed_piece_and_the_list_name():
    r = _long_row()
    assert len(r["cell"]) > 600
    assert r["item"] == "SUN-3/3.6/5/6K-SG04LP1-EU"
    assert r["list_name"] == "Deye's list of inverters"
    assert {"item", "list_name"} <= set(ROW_FIELDS)
    assert rows.list_name("deye-0133") == "Deye's list of batteries"


playwright = pytest.importorskip("playwright.sync_api")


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


def test_the_phone_shows_the_piece_and_yes_and_no_on_the_first_screen(page):
    found = confirm.find_rows(DEYE_DEYE, lists_for(DEYE_DEYE))
    res = {"mode": "confirm", "state": "confirm_name", "question": "Is this your inverter?", "meta": found["meta"],
           "rows": [{k: r.get(k) for k in ROW_FIELDS} for r in found["rows"]]}
    page.evaluate("([r, a]) => CP_TEST.render(r, a)", [res, DEYE_DEYE])
    text = page.inner_text("#out")
    assert "SUN-3/3.6/5/6K-SG04LP1-EU" in text and "Deye's list of inverters" in text
    assert page.evaluate("() => document.querySelector('#out details.whole-cell').open") is False
    assert "SUN-14/15/16/18/20K" not in text  # the rest of the cell is closed away
    for b in ("#yes", "#no"):
        box = page.locator(b).bounding_box()
        assert box["y"] + box["height"] <= 844, f"{b} ends at {box['y'] + box['height']}"
