"""The judge link: https://crossedpair.pages.dev/#judge=<code>.

The page reads the code on load, keeps it in sessionStorage, takes it out of the address bar at once, and sends it
only as the X-Judge-Code header of the POST to our own API. A right code reaches the live path before the public
day (here the stand in of tools/dev_server.py, no paid call); a wrong code or none gets the public door.
The code below is made up for this test.
"""
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CODE = "made-up-judge-code-4f7a1c9e2b"
ASK = {"inverter": {"brand": "Victron Energy", "model": "MultiPlus-II 48/5000"},
       "battery": {"brand": "Deye", "model": "SE-G5.1 Pro-B"}}

playwright = pytest.importorskip("playwright.sync_api")


def _port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture(scope="module")
def site():
    port = _port()
    env = dict(os.environ, LOCAL_JUDGE_CODE=CODE, LOCAL_PUBLIC_FIRST_DAY="2099-01-01", CROSSED_PAIR_NO_AI="1")
    proc = subprocess.Popen([sys.executable, str(ROOT / "tools" / "dev_server.py"), "--port", str(port)], cwd=ROOT,
                            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    base = f"http://127.0.0.1:{port}/"
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    try:
        yield base
    finally:
        proc.kill()
        proc.wait()


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as p:
        try:
            b = p.chromium.launch(headless=True, args=["--mute-audio"])
        except Exception as e:  # no browser installed on this copy
            pytest.skip(f"no headless chromium: {e}")
        yield b
        b.close()


def _open(browser, url):
    page = browser.new_page()
    seen, logs = [], []
    page.on("request", lambda r: seen.append((r.method, r.url, r.headers.get("x-judge-code"))))
    page.on("console", lambda m: logs.append(m.text))
    page.goto(url, wait_until="networkidle")
    return page, seen, logs


def _ask(page):
    """One POST to our API from inside the page, the way app.js sends it."""
    return page.evaluate("""async ask => {
        document.getElementById("ib").value = ask.inverter.brand; document.getElementById("im").value = ask.inverter.model;
        document.getElementById("bb").value = ask.battery.brand; document.getElementById("bm").value = ask.battery.model;
        const wait = new Promise(r => { const o = window.fetch; window.fetch = async (...a) => { const res = await o(...a);
          if (String(a[0]).includes("/api/answer")) res.clone().json().then(r); return res; }; });
        document.getElementById("go").click();
        return await wait;
    }""", ASK)


def test_the_code_leaves_the_address_at_once_and_stays_in_the_tab(site, browser):
    page, seen, logs = _open(browser, site + "#judge=" + CODE)
    assert CODE not in page.url and "judge" not in page.url
    assert page.evaluate("sessionStorage.getItem('cp_judge')") == CODE
    page.reload(wait_until="networkidle")
    assert page.evaluate("sessionStorage.getItem('cp_judge')") == CODE
    assert CODE not in page.content()
    assert not any(CODE in u for _, u, _ in seen)
    page.close()


def test_a_right_code_goes_live_before_the_public_day_and_only_our_api_gets_it(site, browser):
    page, seen, logs = _open(browser, site + "#judge=" + CODE)
    res = _ask(page)
    assert res.get("why") != "public_not_open" and res.get("mode") != "paused", res
    posts = [h for m, u, h in seen if m == "POST" and u.endswith("/api/answer")]
    assert posts and all(h == CODE for h in posts)
    assert all(h is None for m, u, h in seen if not u.endswith("/api/answer"))
    assert not any(CODE in u for _, u, _ in seen)
    assert not any(CODE in t for t in logs)
    assert CODE not in page.content()
    page.close()


def test_a_wrong_code_or_none_gets_the_public_door(site, browser):
    for url in (site + "#judge=wrong-" + CODE, site):
        page, seen, logs = _open(browser, url)
        res = _ask(page)
        assert res.get("mode") == "paused" and res.get("why") == "public_not_open", res
        assert "judge" not in page.url
        page.close()


def test_the_page_sends_the_header_only_to_its_own_api():
    js = (ROOT / "app" / "app.js").read_text(encoding="utf-8")
    assert "X-Judge-Code" in js and "replaceState" in js and "sessionStorage" in js
    assert "judge_code" not in js  # never in the body, a query or a link


def test_the_server_limits_wrong_codes_and_compares_in_constant_time():
    src = (ROOT / "engine" / "serve.py").read_text(encoding="utf-8")
    assert "hmac.compare_digest" in src
    from engine.serve import WRONG_CODES_PER_HOUR
    assert WRONG_CODES_PER_HOUR <= 10


def test_the_link_check_says_judge_for_the_right_code_and_never_prints_it(site, tmp_path):
    good, bad = tmp_path / "good.txt", tmp_path / "bad.txt"
    good.write_text(CODE + "\n", encoding="utf-8")
    bad.write_text("wrong-" + CODE, encoding="utf-8")
    run = lambda f: subprocess.run([sys.executable, str(ROOT / "tools" / "judge_link_check.py"), f"--base={site}", f"--code=file:{f}"],
                                   capture_output=True, text=True, timeout=120, cwd=ROOT)
    r = run(good)
    assert r.returncode == 0, r.stdout + r.stderr
    out = json.loads(r.stdout)
    assert out == {"door": "judge", "address_clean": True, "kept_after_reload": True, "paid_call": False}
    assert CODE not in r.stdout + r.stderr
    r = run(bad)
    assert r.returncode == 1 and json.loads(r.stdout)["door"] == "public"
    assert CODE not in r.stdout + r.stderr
