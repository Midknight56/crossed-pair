"""For the whole test run: no key and a dead address, so no test can reach the AI. Set at import,
so child processes that a test starts get it too. Live runs are tools, never tests."""
import os

os.environ["CROSSED_PAIR_NO_AI"] = "1"
