"""Words on the page that a stranger read wrong. $0, no model call, headless only.

The settings line of a paper that does not name this pair ran its parts together:
"PCS port: CAN protocol, baud rate 500kbps Battery B manual, page 9 It does not name this inverter."
The step "Is this your inverter?" said "the battery's own cell", which reads like a part of the battery."""
import re
from pathlib import Path

import pytest

playwright = pytest.importorskip("playwright.sync_api")

from tests.test_note_safety import _port, browser, stop  # noqa: F401  (the shared headless browser)

ROOT = Path(__file__).resolve().parent.parent


def test_the_confirm_step_does_not_speak_of_a_cell_of_the_battery():
    js = (ROOT / "app" / "app.js").read_text(encoding="utf-8")
    assert "battery's own cell" not in js
    assert "Next: what this row says about your battery, and any note of the list that limits this pair." in js


def test_a_rule_reason_names_no_cell_of_the_battery():
    rows = (ROOT / "engine" / "rows.py").read_text(encoding="utf-8")
    assert "its own cell is missing" not in rows


@pytest.fixture(scope="module")
def example_page(browser):  # noqa: F811
    import socket
    import subprocess
    import sys
    import time
    port = _port()
    proc = subprocess.Popen([sys.executable, str(ROOT / "tools" / "dev_server.py"), "--port", str(port)], cwd=ROOT,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    pg = browser.new_page(viewport={"width": 1366, "height": 900})
    try:
        pg.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle")
        pg.click("#ex1")
        pg.wait_for_selector(".settings-note", timeout=60000)
        yield pg
    finally:
        pg.close()
        stop(proc)


def test_each_settings_line_ends_its_parts_with_a_full_stop(example_page):
    parts = example_page.evaluate("""[...document.querySelectorAll('.settings-note .panel > p')].map(p => ({
        before: p.querySelector('.cite') ? p.querySelector('.cite').previousSibling.textContent : '',
        cite: p.querySelector('.cite') ? p.querySelector('.cite').textContent : '', all: p.textContent}))""")
    assert parts, "the saved example shows a setting of a paper that does not name this pair"
    for x in parts:
        assert x["before"].rstrip().endswith("."), x["all"]  # the setting itself ends with a full stop
        assert x["cite"].rstrip().endswith("."), x["all"]    # and so does its source
        assert not re.search(r"page \d+ [A-Z]", x["all"]), x["all"]
        assert x["all"].strip().endswith("."), x["all"]
