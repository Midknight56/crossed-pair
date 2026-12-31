"""Make the page pictures of the two saved examples on this computer ($0, no AI call).

    python tools/cut_examples.py

Run it after tools/fetch_papers.py, tools/words.py and tools/cut_all_rows.py (README, "How to run it on your own
computer"). The pictures are pieces of the makers' papers, so git does not hold them (data/raw/cuts). The script runs the
real engine again with the cable answer that each example file holds (app/examples/<id>.json), so it makes the same
pictures with the same names. It ends with the list of pictures that the examples name and that are still missing.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools import make_examples  # noqa: E402

EXAMPLES = ROOT / "app" / "examples"


def named(name):
    """Every picture of /cuts/ that the example file names."""
    return set(re.findall(r'/cuts/([^"]+)', (EXAMPLES / f"{name}.json").read_text(encoding="utf-8")))


def main(cuts=None):
    from engine import present, rowview
    if cuts is not None:
        present.CUTS = rowview.CUTS = Path(cuts)
    present.CABLES_SHOWN = True
    make_examples.dev_server.register()
    missing = []
    for name, (inv, bat) in make_examples.EXAMPLES.items():
        saved = json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
        cable = (saved.get("answer") or {}).get("cable")
        make_examples.run(inv, bat, cable_out=cable or None)
        missing += [f"{name}: {n}" for n in sorted(named(name)) if not (present.CUTS / n).exists()]
    for m in missing:
        print("missing", m)
    print("all pictures of the examples are made" if not missing else f"{len(missing)} missing")
    return missing


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
