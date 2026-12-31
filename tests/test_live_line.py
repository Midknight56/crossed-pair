"""Found in our own test walk: while live answers are closed, one short line by the button says when they open; it goes away
when they are open. The day comes from app/config.json, which must equal the server's PUBLIC_FIRST_DAY."""
import json
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from engine import serve
from tools import dev_server
from tools.shoot_first import free_port

playwright = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]
LINE = "Live answers open on 11 March 2027. The two examples work now."


def test_the_page_day_is_the_server_day():
    cfg = json.loads((ROOT / "app" / "config.json").read_text(encoding="utf-8"))
    assert cfg["live_opens"] == serve.PUBLIC_FIRST_DAY.isoformat()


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


def _line(b, base, opens):
    page = b.new_page()
    page.route("**/config.json", lambda r: r.fulfill(json={"cables_shown": True, "live_opens": opens}))
    page.goto(base)
    page.wait_for_timeout(500)
    el = page.query_selector("#liveline")
    out = el.inner_text() if el and el.is_visible() else None
    page.close()
    return out


def test_the_line_shows_while_live_answers_are_closed(site):
    assert _line(*site, "2099-03-11") == LINE.replace("11 March 2027", "11 March 2099")


def test_the_line_goes_away_when_live_answers_are_open(site):
    assert _line(*site, "2020-03-11") is None
