"""Every wire the page draws equals the answer's pins, for every saved answer.
The check reads the drawn SVG (data-from, data-to on each wire group), not the code that made it. It runs in its own
process: it loads the practice manuals, which the other tests must not see."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_every_drawn_wire_is_the_answers_pin_pair():
    pytest.importorskip("playwright.sync_api")
    if not (ROOT / "results" / "cable-test").exists():
        pytest.skip("the saved model replies (they quote the makers' manuals) are not in the public copy")
    run = subprocess.run([sys.executable, str(ROOT / "tools" / "shoot_look.py"), "--wires"], cwd=ROOT,
                         capture_output=True, text=True, timeout=600)
    assert run.returncode == 0, run.stderr[-2000:]
    out = json.loads(run.stdout.strip().splitlines()[-1])
    assert out["checked"] >= 10 and out["pin_sets"] >= 5, out
    assert out["wrong"] == [], out["wrong"]
    assert out["unnamed"] == [], out["unnamed"]  # every wired pin shows its CAN name, above and below
