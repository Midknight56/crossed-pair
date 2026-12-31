"""--rows <file.json>: other manuals and rows, read at run time."""
import json

import pytest

from engine import cable, docs
from tools import cable_test


def test_a_rows_file_registers_only_its_manuals(tmp_path, monkeypatch):
    if not docs.doc_path("pylontech-us3000c-ul").exists():
        pytest.skip("the maker's paper pylontech-us3000c-ul is not in data/raw; fetch it with: python tools/fetch_papers.py")
    monkeypatch.setattr(cable, "COVERS", dict(cable.COVERS))
    monkeypatch.setattr(cable, "LEAVE_OUT", dict(cable.LEAVE_OUT))
    monkeypatch.setattr(docs, "FILES", dict(docs.FILES))
    f = tmp_path / "rows.json"
    f.write_text(json.dumps({
        "manuals": {"x-inv": {"file": str(docs.doc_path("victron-gx-manual")), "maker": "Victron Energy",
                              "model": "Cerbo GX", "kind": "inverter"},
                    "x-bat": {"file": str(docs.doc_path("pylontech-us3000c-ul")), "maker": "Pylontech",
                              "model": "US3000C", "kind": "battery", "leave_out": [3]}},
        "rows": [{"id": "N1", "a": {"maker": "Victron Energy", "model": "Cerbo GX", "doc": "x-inv"},
                  "b": {"maker": "Pylontech", "model": "US3000C", "doc": "x-bat"},
                  "key": {"kind": "map", "can": {"CANH": [7, 4], "CANL": [8, 5]}}},
                 {"id": "N2", "a": {"maker": "Victron Energy", "model": "Cerbo GX", "doc": "x-inv"},
                  "b": {"maker": "Pylontech", "model": "US3000C", "doc": "x-bat"}, "key": {"kind": "papers_silent"}}]}))
    rows = cable_test.load_rows(str(f))
    assert set(cable.COVERS) == {"x-inv", "x-bat"}
    assert cable.LEAVE_OUT["x-bat"] == [3]
    assert rows["N1"][2] == {"kind": "map", "can": {"CANH": (7, 4), "CANL": (8, 5)}}
    assert rows["N2"][2] == {"kind": "silent"}
    pair = cable_test.pair_of(rows["N1"])
    assert cable._find_all("inverter", pair["inverter"]) == ["x-inv"]
    assert cable._find_all("battery", pair["battery"]) == ["x-bat"]
