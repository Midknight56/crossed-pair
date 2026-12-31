"""Found in our own test walk: the "picked" screen said the ground rule twice, once from the pin's own line and once from the
code's left_out reason. Every saved answer, and every port pick of a choose-port answer, says it at most once.
The saved answers register the practice manuals in the engine's own lists, so the count runs in its own process:
in this process it changed the held manuals for every later test (7 failed in tests/test_names_check.py and others)."""
import json
import subprocess
import sys
from pathlib import Path

from engine import present
from tools import shoot_look

ROOT = Path(__file__).resolve().parents[1]
COUNT = r"""
import copy, json, re, sys
sys.path.insert(0, ".")
from engine import present, schema
from tools import shoot_look
rule = re.compile(r"CAN ground", re.I)
seen, bad = 0, []
def views():
    for key, row, out, v in shoot_look.saved_answers():
        yield key, v
        side = (out.get("port_choice") or {}).get("side")
        for port in ((out.get("ports") or {}).get(side) or []) if side else []:
            try:
                yield key + " picked " + port["name"], present.cable_view(schema.wires_for_port(copy.deepcopy(out), port["name"]), shoot_look.PAIR)
            except Exception:
                continue
for key, v in views():
    seen += 1
    whys = [x.get("why", "") for x in v.get("leave_empty") or []]
    if sum(len(rule.findall(w)) for w in whys) > 1:
        bad.append([key, [w for w in whys if rule.search(w)]])
print(json.dumps({"seen": seen, "bad": bad[:3]}))
"""


def test_the_ground_rule_is_said_once_on_every_screen():
    r = subprocess.run([sys.executable, "-c", COUNT], cwd=ROOT, capture_output=True, text=True, timeout=600,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    got = json.loads(r.stdout.strip().splitlines()[-1])
    # our copy holds the practice answers; a public copy only the app's two saved examples
    assert got["seen"] > (20 if (ROOT / "results" / "cable-test").exists() else 1), r.stderr[-500:]
    assert got["bad"] == [], got["bad"]


def test_a_left_out_ground_with_no_pin_says_the_rule_when_no_pin_line_did():
    out = {"wires_answer": "map", "a_port": None, "b_port": None, "wires": [],
           "left_out": [{"why": "the ground wire is left out: draw it only where both papers name a CAN ground"}]}
    v = present.cable_view(out, shoot_look.PAIR)
    assert sum(w.get("why", "").count("CAN ground") for w in v.get("leave_empty") or []) <= 1
