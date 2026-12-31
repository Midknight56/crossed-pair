"""Found in the fourth outside check: on a phone the line "This cable goes into the Victron GX device ..., not into the
MultiPlus-II itself" stood below the drawing, off the first screen, while the drawing over it is labelled "Inverter".
The line now stands above the drawing on a phone too, as on a computer, where it sits beside the drawing."""
import threading
from http.server import ThreadingHTTPServer

import pytest

from tools import dev_server
from tools.shoot_first import free_port

PAIR = {"id": "web", "inverter": {"brand": "Victron", "model": "MultiPlus-II 48/5000"},
        "battery": {"brand": "Deye", "model": "SE-G5.1 Pro-B"}}
playwright = pytest.importorskip("playwright.sync_api")


def answer():
    s = dev_server.make_server()
    row = next(x for x in s.answer("t", PAIR)["rows"] if x.get("can_confirm"))
    return s.answer("t", PAIR, confirm={"ref": row["ref"], "answer": "yes"})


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


@pytest.mark.parametrize("width", [390, 1366])
def test_the_gx_line_is_not_below_the_drawing(browser, width):
    res = answer()
    assert "GX" in res["answer"]["cable_view"]["goes_into"]["text"]
    b, url = browser
    pg = b.new_page(viewport={"width": width, "height": 844})
    pg.goto(url)
    pg.evaluate("([r, a]) => CP_TEST.render(r, a)", [res, PAIR])
    goes, drawing = pg.evaluate("""() => ['.port-note.goes', '.answer-drawing'].map(s =>
      document.querySelector('#out ' + s).getBoundingClientRect().top)""")
    pg.close()
    assert goes < drawing + (400 if width > 760 else 0), f"GX line at {goes}, drawing at {drawing}"
