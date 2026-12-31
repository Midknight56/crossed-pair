"""Found in our own test walk: how many drawn secret cables of the passing test (version 5) rest on the model's second look.
Counted again here from the two run files (field out.witness); the result file and the README must say the same. The run
files are not public: a public copy skips the count and keeps the words check."""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RUNS = [ROOT / "results" / "cable-test" / f for f in ("live-rows-20261228-220702.jsonl", "live-rows-20261228-221149.jsonl")]
RESULT = (ROOT / "docs" / "CABLE-SECRET-RESULT-5.md").read_text(encoding="utf-8")


def _count():
    drawn, second = [], {}
    for f in RUNS:
        for line in f.open(encoding="utf-8"):
            r = json.loads(line)
            out = r.get("out") or {}
            if out.get("wires_answer") != "map":
                continue
            drawn.append(r["row"])
            ends = [s for s, how in (out.get("witness") or {}).items() if how == "second_ai"]
            if ends:
                second[r["row"]] = ends
    return drawn, second


def test_the_result_file_gives_the_count_from_the_run_files():
    if not all(f.exists() for f in RUNS):
        pytest.skip("the run files are not in a public copy")
    drawn, second = _count()
    assert len(drawn) == 12
    plain = sorted(set(drawn) - set(second))
    assert f"Of the {len(drawn)} drawn cables, {len(plain)} were confirmed at both ends" in RESULT
    assert ", ".join(plain) in RESULT
    assert f"{len(second)} needed the model's second look" in RESULT
    for row, ends in second.items():
        where = "both ends" if len(ends) == 2 else ("inverter end" if ends == ["a"] else "battery end")
        assert f"{row} ({where})" in RESULT, row


def test_the_readme_and_the_devpost_text_say_the_same_count():
    m = re.search(r"Of the (\d+) drawn cables, (\d+) were confirmed at both ends.*?(\d+) needed the model's second look",
                  RESULT, re.S)
    assert m, "the result file has no count"
    drawn, plain, second = m.groups()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "we do not say which reader checked which cable" not in readme
    assert f"{plain} of the {drawn} drawn cables were confirmed at both ends by the text layer or the scanner" in readme
    assert f"{second} needed the model's second look at one or both ends" in readme
