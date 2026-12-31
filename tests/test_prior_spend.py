"""The host's hard stop counts what was already spent.

The host's money rows start empty, so without this the $12.00 stop would not see our tests' spend.
"""
import ast
from pathlib import Path

from engine import serve

ROOT = Path(__file__).resolve().parents[1]


def test_the_earlier_spend_is_one_named_constant_with_its_source():
    assert serve.PRIOR_SPEND_DOLLARS == 5.3861
    src = (ROOT / "engine" / "serve.py").read_text(encoding="utf-8")
    line = next(x for x in src.splitlines() if x.startswith("PRIOR_SPEND_DOLLARS"))
    assert "spend ledgers" in line and "30 Dec 2026" in line


def test_both_shares_still_fit_under_the_stop():
    assert serve.PRIOR_SPEND_DOLLARS + serve.JUDGE_SHARE_DOLLARS + serve.PUBLIC_SHARE_DOLLARS <= serve.HARD_STOP_DOLLARS


def test_the_host_ledger_starts_from_the_earlier_spend():
    tree = ast.parse((ROOT / "host" / "entry.py").read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "HostLedger")
    init = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "__init__")
    calls = [n for n in ast.walk(init) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "__init__"]
    kws = {k.arg: ast.unparse(k.value) for c in calls for k in c.keywords}
    assert kws.get("prior_spend") == "PRIOR_SPEND_DOLLARS"


def test_the_stop_sees_the_earlier_spend(tmp_path):
    led = serve.SpendLedger(tmp_path / "l.jsonl", prior_spend=serve.PRIOR_SPEND_DOLLARS)
    assert led.money(0)["total"] == serve.PRIOR_SPEND_DOLLARS
    led.add(serve.HARD_STOP_DOLLARS - serve.PRIOR_SPEND_DOLLARS, 0, "x", door="judge")
    assert led.money(0)["total"] >= serve.HARD_STOP_DOLLARS
