"""Print the live app's money: judge share, public share, today's public spend, and the hard stop.

The first line says LOW when the judge share left is under $1.00.
Reads only the two ledgers on disk. No key, no model call.

    python tools/money.py
"""
import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.client import Ledger  # noqa: E402
from engine.serve import FREE_CREDIT_DOLLARS, TEST_BUDGET_DOLLARS, SpendLedger, money_report  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--app-ledger", default=str(ROOT / "results" / "app-spend.jsonl"))
    ap.add_argument("--test-ledger", default=str(ROOT / "results" / "ledger.jsonl"))
    a = ap.parse_args(argv)
    tests = Ledger(a.test_ledger, FREE_CREDIT_DOLLARS, TEST_BUDGET_DOLLARS).used()
    app = SpendLedger(a.app_ledger, prior_spend=tests)
    if app.fault:
        print(f"FAULT: {app.fault}")
        return 2
    print(money_report(app.money(time.time())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
