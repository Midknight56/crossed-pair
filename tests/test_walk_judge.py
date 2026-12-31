"""The tool tools/walk.py --judge reads the judge code from an environment variable
or a file, sends it as X-Judge-Code, never prints it, and refuses to run without --max-dollars."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CODE = "walk-test-code-91d2c"


def test_the_code_from_an_environment_variable(monkeypatch):
    from tools import walk
    monkeypatch.setenv("CP_TEST_JUDGE", f"  {CODE}\n")
    assert walk.judge_code("env:CP_TEST_JUDGE") == CODE


def test_the_code_from_a_file(tmp_path):
    from tools import walk
    (tmp_path / "plain.txt").write_text(CODE + "\n", encoding="utf-8")
    (tmp_path / "vars.txt").write_text(f"# a note\nOTHER=x\nCROSSED_PAIR_JUDGE_CODE={CODE}\n", encoding="utf-8")
    assert walk.judge_code(f"file:{tmp_path / 'plain.txt'}") == CODE
    assert walk.judge_code(f"file:{tmp_path / 'vars.txt'}") == CODE


def test_no_code_found_is_refused(tmp_path):
    from tools import walk
    with pytest.raises(SystemExit):
        walk.judge_code("env:CP_TEST_JUDGE_MISSING")
    with pytest.raises(SystemExit):
        walk.judge_code(f"file:{tmp_path / 'none.txt'}")


def test_judge_without_max_dollars_is_refused_and_the_code_is_not_printed():
    env = dict(os.environ, CP_TEST_JUDGE=CODE)
    # a dead address and --free: even a walk.py that ignored --judge could make no paid call (on 29 Dec 2026 the red
    # run of this test, before --judge existed, walked for real and spent $0.013026)
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "walk.py"), "--judge=env:CP_TEST_JUDGE", "--only=1",
                        "--free", "--base=http://127.0.0.1:9/"],
                       cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 2 and "--max-dollars" in r.stdout
    assert CODE not in r.stdout + r.stderr
