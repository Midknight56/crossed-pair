"""The rings on the makers' pin tables. On the answer for Deye SUN-6K-SG04LP1-EU with Pylontech
US3000C the Pylontech table had no ring and no line 'The page prints "CAH-L" for pin 5.': the live server hands the
port's pins with number keys (4), the cut looked them up as text ("4"), found none, and drew no ring. The Deye
SE-G5.1 Pro-B PCS table is a picture with no text layer, so it had no ring either; the saved scanner words hold its
boxes (the film rings pins 4 and 5 from them). Every drawn side of every saved answer now has a ring for each used
pin, or a line that says why it has none. The saved answers register the practice manuals in the engine's own lists,
so that check runs in its own process."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from engine import docs, present

ROOT = Path(__file__).resolve().parents[1]

PYLON = {"doc": "pylontech-us3000c-ul", "page": 19, "name": "A/CAN",
         "pins": {1: "These pins shall be NULL", 2: "If not, may influence communication", 3: "between BMS and inverter",
                  4: "CAN-H", 5: "CAN-L", 6: "CAN-GND", 7: "NA", 8: "NA"}}
DEYE_PCS = {"doc": "deye-se-g5.1-pro-b", "page": 10, "name": "PCS Port",
            "pins": {"1": "485-B", "2": "485-A", "4": "CANH", "5": "CANL", "7": "485-A", "8": "485-B"}}


def held(port):
    if not docs.doc_path(port["doc"]).is_file():
        pytest.skip("the maker's paper is not in this copy (python tools/fetch_papers.py)")


def rings(paper):
    return (present.cut_info(paper["picture"]) or {}).get("rings")


def test_number_keys_still_ring_the_port_s_own_cells():
    held(PYLON)
    p = present._paper(PYLON, "b", {4, 5})
    assert p["printed_notes"] == ['The page prints "CAH-L" for pin 5.']
    assert rings(p) == 2


def test_a_picture_table_is_ringed_from_the_saved_scanner_words():
    held(DEYE_PCS)
    if not docs.ocr_words(DEYE_PCS["doc"], DEYE_PCS["page"]):
        pytest.skip("the scanner words are not made in this copy (python tools/words.py)")
    p = present._paper(DEYE_PCS, "b", {4, 5})
    assert rings(p) == 2


CHECK = r"""
import json, sys
sys.path.insert(0, ".")
from engine import present
from tools import shoot_look
seen, bad = 0, []
for key, row, out, v in shoot_look.saved_answers():
    if v.get("kind") != "map":
        continue
    for p in v.get("papers") or []:
        if not p.get("picture"):
            continue
        seen += 1
        n = (present.cut_info(p["picture"]) or {}).get("rings") or 0
        why = [t for t in p.get("printed_notes") or [] if t.startswith("No ring")]
        if n < len(p.get("used") or []) and not why:
            bad.append([key, p.get("source"), n, p.get("used")])
print(json.dumps({"seen": seen, "bad": bad[:5], "bad_count": len(bad)}))
"""


def test_every_drawn_side_of_every_saved_answer_has_its_rings_or_a_reason():
    r = subprocess.run([sys.executable, "-c", CHECK], cwd=ROOT, capture_output=True, text=True, timeout=900,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    got = json.loads(r.stdout.strip().splitlines()[-1])
    assert got["seen"] > (20 if (ROOT / "results" / "cable-test").exists() else 1), r.stderr[-500:]
    assert got["bad"] == [], got
