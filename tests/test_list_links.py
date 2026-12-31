"""Found in the fourth outside check: the Pylontech and Deye lists had no link beside the row, while the manuals did.
tools/check_links.py now also asks each list's own address (data/lists.json); a list whose address answered gets a
link beside its row, at the page for a PDF. A list whose address did not answer gets none."""
import json
from pathlib import Path

from engine import confirm

ROOT = Path(__file__).resolve().parent.parent


def checked():
    return json.loads((ROOT / "data" / "link_ok.json").read_text(encoding="utf-8")).get("lists", {})


def test_the_checker_asks_the_lists_too():
    assert "lists.json" in (ROOT / "tools" / "check_links.py").read_text(encoding="utf-8")
    assert {"pylontech-2.38", "deye-0133", "deye-0002"} & set(checked())


def test_a_list_that_answered_gets_its_link_and_one_that_did_not_gets_none():
    ok = checked()
    lists = json.loads((ROOT / "data" / "lists.json").read_text(encoding="utf-8"))
    meta = confirm.list_meta(sorted(lists))
    for lid in lists:
        if lid in ok:
            assert meta[lid]["link"] == ok[lid]["url"], lid
        else:
            assert "link" not in meta[lid], lid


def test_the_page_links_the_list_line():
    js = (ROOT / "app" / "app.js").read_text(encoding="utf-8")
    assert "m.link" in js
