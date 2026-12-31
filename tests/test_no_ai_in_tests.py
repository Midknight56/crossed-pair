"""No test reaches the AI by default: tests/conftest.py sets
CROSSED_PAIR_NO_AI=1 for the whole run, child processes included. Then the key reader gives no key and every client
points at a dead address, so a test that tries to call the AI fails at once."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_the_switch_is_on_for_the_whole_run():
    assert os.environ.get("CROSSED_PAIR_NO_AI") == "1"


def test_no_key_is_read():
    from tools.first_test import read_key
    assert read_key() is None


def test_a_child_process_reads_no_key_either():
    r = subprocess.run([sys.executable, "-c", "from tools.first_test import read_key; print(read_key() is None)"],
                       cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.stdout.strip() == "True"


def test_a_test_that_tries_to_call_the_ai_fails():
    from engine.client import DEAD_BASE, NebiusClient
    client = NebiusClient("a-made-up-key", retry_waits=())
    assert str(client.http.base_url).startswith(DEAD_BASE)  # checked before any call can go out
    with pytest.raises(Exception) as e:
        client.chat("nvidia/Nemotron-3.5-Super-VL", [{"role": "user", "content": "hi"}])
    assert "connect" in type(e.value).__name__.lower() or "connect" in str(e.value).lower()
