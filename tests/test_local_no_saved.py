"""The grey hint pair (Growatt SPF 5000 ES with Pylontech US3000C) ended in "not sure" on the local copy: the local
server holds no saved reply for those two manuals, so the stand-in gave none, and the page then told the person that
"our reader" found no pin table. Live, that pair draws 4 to 4 and 5 to 5. The local server now says in plain words that
this copy has no saved reading, and the grey hint is the pair whose saved reply is in every copy."""
import json
import re
from pathlib import Path

from tools import dev_server

ROOT = Path(__file__).resolve().parent.parent
SAY = "This copy has no saved reading of these two manuals, so it draws no cable here. A live answer reads them."


def run(inv, bat):
    s = dev_server.make_server()
    pair = {"id": "web", "inverter": inv, "battery": bat}
    r = s.answer("t", pair)
    row = next(x for x in r["rows"] if x.get("can_confirm"))
    return s.answer("t", pair, confirm={"ref": row["ref"], "answer": "yes"})["answer"]


def test_a_pair_with_no_saved_reply_says_so():
    a = run({"brand": "Growatt", "model": "SPF 5000 ES"}, {"brand": "Pylontech", "model": "US3000C"})
    assert a["cable_view"]["kind"] == "no_saved" and a["cable_view"]["text"] == SAY


def test_the_grey_hint_is_the_pair_with_a_saved_reply_in_every_copy():
    html = (ROOT / "app" / "index.html").read_text(encoding="utf-8")
    hint = dict(re.findall(r'id="(ib|im|bb|bm)"[^>]*placeholder="([^"]+)"', html))
    saved = json.loads((ROOT / "data" / "saved-replies" / "victron-deye.json").read_text(encoding="utf-8"))
    assert saved["docs"]  # the one saved reply of the public copy
    a = run({"brand": hint["ib"], "model": hint["im"]}, {"brand": hint["bb"], "model": hint["bm"]})
    assert a["cable_view"]["kind"] == "map"


def test_the_page_shows_the_no_saved_view():
    js = (ROOT / "app" / "app.js").read_text(encoding="utf-8")
    assert 'v.kind === "no_saved"' in js
