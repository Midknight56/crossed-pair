"""Found in our own test walk: the first screen's drawing cited "Victron GX, page 94", while the answer for the same pair
(the Victron and Deye example) cites the cable manual, page 2. The first screen now cites the same pages as the
example answer."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "app" / "index.html").read_text(encoding="utf-8")
FIRST = (ROOT / "app" / "first.js").read_text(encoding="utf-8")


def test_the_first_screen_cites_the_example_answers_pages():
    ex = json.loads((ROOT / "app" / "examples" / "victron-deye.json").read_text(encoding="utf-8"))
    srcs = [p["source"] for p in ex["answer"]["cable_view"]["papers"]]
    assert "cables manual" in srcs[0] and srcs[0].endswith("web page (page 2 of our printed copy)")
    fig = HTML[HTML.index("<figcaption><span>Victron"):]
    fig = fig[:fig.index("</figcaption>")]
    assert "Victron cable web page" in fig and "Deye SE-G5.1 Pro-B, page 10" in fig
    assert "page 94" not in HTML and "p94" not in FIRST
