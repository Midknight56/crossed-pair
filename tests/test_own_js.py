"""The browser picks the pages of a person's file with the engine's rules.

app/own-core.mjs is the browser's copy of engine/pages.py, engine/schema.py text_signals and the page choice of
engine/own.py. Here the same cases go through both, and every answer must be the same. Needs Node (on this PC)."""
import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from engine import own
from engine.pages import score_page
from engine.schema import norm_signal, text_signals

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="Node is not installed here")

WORDS = ["CAN-H", "CAN_L", "CANH", "CAN L", "can.h", "CAH-L", "RS485-A", "485_B", "485 A", "Pin 4", "PIN", "pin7",
         "broches", "RJ45", "rj-45", "port definition", "définition", "affectation des broches", "BMS", "PCS",
         "lithium mode", "Li-BMS", "battery type", "type de batterie", "LIB", "protocol", "protocole", "500 kbps",
         "9600 bps", "baud", "DIP switch", "dip2", "terminal resistance", "communication", "Contents", "........",
         "Table des matières", "safety", "warning", "the", "inverter", "BAT CAN H", "CAN Hi", "CAN_LO", "CAN2H",
         "GND", "NC", "1", "2", "3", "4", "5", "Ünïcödé", "naïve", "bms_canh", "CAN-H1", "x" * 12, "\u2013", "can-",
         "h", "l", "CAN", "-", "état", "pinout", "spin"]


def _cases():
    rnd = random.Random(20261229)
    files = []
    for _ in range(40):
        n = rnd.randint(1, 30)
        layer = {p: "\n".join(" ".join(rnd.choice(WORDS) for _ in range(rnd.randint(0, 12)))
                              for _ in range(rnd.randint(0, 6))) for p in range(1, n + 1)}
        ocr = {p: [[rnd.choice(WORDS), 0, 0, 1, 1, 0] for _ in range(rnd.randint(0, 8))] if rnd.random() < 0.5 else []
               for p in range(1, n + 1)}
        files.append({"layer": {str(k): v for k, v in layer.items()}, "ocr": {str(k): v for k, v in ocr.items()}})
    labels = WORDS + ["BMS CAN H", "INV 485 A", "rs485b", "Gnd485", "CAN GND", "can1-l", "CANH2", "CAN High", "canlow"]
    return files, labels


def _expected(files, labels):
    out = {"files": [], "norm": [norm_signal(x) for x in labels]}
    for f in files:
        texts = {int(p): own.search_text(t, f["ocr"].get(p)) for p, t in f["layer"].items()}
        out["files"].append({"search": {str(p): t for p, t in texts.items()},
                             "score": {str(p): score_page(t) for p, t in texts.items()},
                             "signals": {str(p): sorted(text_signals(t)) for p, t in texts.items()},
                             "a": own.choose_pages(texts, "a"), "b": own.choose_pages(texts, "b"),
                             "can": own.prints_can_pins(texts)})
    return out


def test_the_browser_picks_the_same_pages_as_the_engine(tmp_path):
    files, labels = _cases()
    (tmp_path / "cases.json").write_text(json.dumps({"files": files, "labels": labels}), encoding="utf-8")
    run = subprocess.run([NODE, str(ROOT / "tests" / "js" / "own_core_check.mjs"), str(tmp_path / "cases.json")],
                         capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert run.returncode == 0, run.stderr[-2000:]
    got, want = json.loads(run.stdout), _expected(files, labels)
    assert got["norm"] == want["norm"]
    for k, (g, w) in enumerate(zip(got["files"], want["files"])):
        for field in ("search", "score", "signals", "a", "b", "can"):
            assert g[field] == w[field], (k, field)
    assert any(w["can"] for w in want["files"]) and not all(w["can"] for w in want["files"])
    assert any(len(w["a"]) > len(w["b"]) for w in want["files"])


def test_the_browser_joins_pdfjs_pieces_into_lines():
    run = subprocess.run([NODE, "--test", str(ROOT / "tests" / "js" / "own_lines.test.mjs")], capture_output=True,
                         text=True, encoding="utf-8", timeout=120)
    assert run.returncode == 0, run.stdout[-3000:] + run.stderr[-2000:]
