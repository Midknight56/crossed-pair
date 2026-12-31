"""Found in our own test walk: each manual's title is a link to its address in data/manuals.json, in a new tab, at the page
for a PDF. Only addresses that answered (tools/check_links.py, data/link_ok.json) are linked."""
import json
from pathlib import Path

from engine import present

ROOT = Path(__file__).resolve().parents[1]
PYLON = "https://cdn.shopify.com/s/files/1/0497/4749/3026/files/US3000C_Manual_UL-Volts-Energies.pdf"


def test_a_pdf_link_opens_at_the_page():
    assert present.manual_link("pylontech-us3000c-ul", 19) == PYLON + "#page=19"


def test_a_web_page_gets_no_page_mark_and_an_unknown_paper_no_link():
    assert "#page" not in present.manual_link("victron-ve-can-bms-cable", 3)
    assert present.manual_link("deye-0133", 2) is None  # a list, not a manual
    assert present.manual_link("own-123", 1) is None


def test_the_paper_of_an_answer_carries_its_link():
    port = {"name": "A/CAN", "doc": "pylontech-us3000c-ul", "page": 19,
            "pins": {"4": "CAN-H", "5": "CAN-L", "6": "CAN-GND"}}
    assert present._paper(port, "b", {4, 5})["link"] == PYLON + "#page=19"


def test_only_answering_addresses_are_linked():
    ok = json.loads((ROOT / "data" / "link_ok.json").read_text(encoding="utf-8"))["links"]
    assert present.manual_link("pylontech-us3000c-ul", 1) and "pylontech-us3000c-ul" in ok


def test_the_page_opens_the_link_in_a_new_tab():
    js = (ROOT / "app" / "app.js").read_text(encoding="utf-8")
    assert 'function srcLink(p)' in js and 'target="_blank" rel="noopener"' in js
    assert js.count("srcLink(") >= 5
