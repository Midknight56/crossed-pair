"""Found in our own test walk: a fresh copy that follows the README steps shows every picture of the two saved examples.
The pictures are pieces of the makers' papers, so git does not hold them: the steps must make them."""
import json
import re
import shutil
from pathlib import Path

import pytest

from tools import fetch_papers

ROOT = Path(__file__).resolve().parent.parent


def test_the_fetch_script_gets_the_printed_copy_of_the_victron_cable_page():
    """The Victron cable page is a web page: the app cuts its printed copy, so the fetch script must get it too."""
    from engine import present
    got = fetch_papers.printed_copies()
    assert set(got) == set(present.PRINTED_COPY)
    url, path, text16 = got["victron-ve-can-bms-cable"]
    assert url.endswith("?do=export_pdf") and path.name == "victron_vecan_bms_cables_cable-page.pdf"
    if path.exists():  # the print date changes each time: the check reads the words without it
        assert fetch_papers.printed_text16(path) == text16


def test_the_readme_names_the_step_that_makes_the_example_pictures():
    steps = (ROOT / "README.md").read_text(encoding="utf-8").split("```bash", 1)[1].split("```", 1)[0]
    assert "python tools/cut_examples.py" in steps
    assert steps.index("tools/fetch_papers.py") < steps.index("tools/cut_examples.py")


def test_the_step_makes_every_picture_the_examples_name(tmp_path):
    from engine import docs, present, rowview
    for f in ("victron_vecan_bms_cables_cable-page.pdf",):
        if not (docs.RAW / "manuals" / "cable-test" / f).exists():
            pytest.skip("the makers' papers are not fetched on this computer")
    from tools import cut_examples
    keep = present.CUTS, rowview.CUTS
    try:
        assert cut_examples.main(tmp_path) == []
    finally:
        present.CUTS, rowview.CUTS = keep
    names = set()
    for f in (ROOT / "app" / "examples").glob("*.json"):
        names |= set(re.findall(r'/cuts/([^"]+)', f.read_text(encoding="utf-8")))
    assert names and all((tmp_path / n).exists() for n in names)


def test_both_examples_open_with_no_missing_picture(tmp_path):
    """The pictures come only from the folder the step filled: a picture the step does not make is a 404."""
    import threading
    from http.server import ThreadingHTTPServer
    from engine import docs, present, rowview
    from tools import cut_examples, dev_server
    from tools.shoot_first import free_port
    if not (docs.RAW / "manuals" / "cable-test" / "victron_vecan_bms_cables_cable-page.pdf").exists():
        pytest.skip("the makers' papers are not fetched on this computer")
    playwright = pytest.importorskip("playwright.sync_api")
    keep = present.CUTS, rowview.CUTS, dev_server.CUTS
    try:
        cut_examples.main(tmp_path)
        dev_server.CUTS = tmp_path
        dev_server.SERVER = dev_server.make_server()
        httpd = ThreadingHTTPServer(("127.0.0.1", free_port()), dev_server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        bad, seen = [], []
        with playwright.sync_playwright() as p:
            try:
                b = p.chromium.launch(headless=True, args=["--mute-audio"])
            except Exception as e:  # no browser installed on this copy
                pytest.skip(f"no headless chromium: {e}")
            for ex in ("#ex1", "#ex2"):
                page = b.new_page()
                page.on("response", lambda r: (seen if r.ok else bad).append(r.url)
                        if "/cuts/" in r.url or "/rows/" in r.url else None)
                page.goto(f"http://127.0.0.1:{httpd.server_address[1]}/")
                page.click(ex)
                page.wait_for_selector(".fig")
                page.wait_for_load_state("networkidle")
                page.close()
            b.close()
        httpd.shutdown()
    finally:
        present.CUTS, rowview.CUTS, dev_server.CUTS = keep
    assert seen and not bad, bad


def test_every_example_reruns_with_its_own_saved_cable(monkeypatch, tmp_path):
    """A fresh public copy holds the saved model reply of one pair only. cut_examples gave the second example's cable
    only for a map, so a fresh copy asked the stand-in again for the other example, took another path and named its
    battery cut a573f2208a, not a87acc51c6 (missing on a fresh copy, 30 Dec 2026)."""
    import json
    from tools import cut_examples, make_examples
    got = {}
    monkeypatch.setattr(make_examples, "run", lambda inv, bat, saved=None, cable_out=None: got.__setitem__((inv, bat), cable_out))
    monkeypatch.setattr(make_examples.dev_server, "register", lambda: None)
    cut_examples.main(cuts=tmp_path)
    for name, pair in make_examples.EXAMPLES.items():
        saved = json.loads((cut_examples.EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
        assert got[pair] == saved["answer"]["cable"], name
