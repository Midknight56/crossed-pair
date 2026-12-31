"""The host pack fits: the page pictures the AI reads are static files under /_p/, which only our own code reads
(through the ASSETS binding); every address under /_p is answered 404 by the Worker; the gate is 45 MiB."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
HOST = ROOT / "dist" / "host"


def config():
    text = (ROOT / "host" / "wrangler.jsonc").read_text(encoding="utf-8")
    return json.loads(re.sub(r"^\s*//.*$", "", text, flags=re.M))


def test_the_gate_is_45_mib_in_both_tools():
    from tools import build_host, host_rehearse
    assert build_host.LIMIT == 45 * 2 ** 20
    assert host_rehearse.LIMIT_MIB == 45


def test_p_is_worker_first_and_the_binding_is_named():
    a = config()["assets"]
    assert "/_p/*" in a["run_worker_first"] and "/_p" in a["run_worker_first"]
    assert a["binding"] == "ASSETS"
    assert a.get("not_found_handling", "none") == "none"  # no page is served in place of a missing file


def test_the_worker_answers_404_under_p_before_the_object():
    src = (ROOT / "host" / "entry.py").read_text(encoding="utf-8")
    assert src.count("if private_path(") == 2  # in the Worker and again in the object
    from host import paths
    for p in ("/_p/x.bin", "/_p", "/_P/x", "/_p/", "//_p/x", "/%5Fp/x", "/%5fp/x", "/_p%2Fx", "/_p./x", "/_p../x",
              "/_p%2e/x", "/./_p/x", "/cuts/../_p/x"):
        assert paths.private_path(p), p
    for p in ("/", "/app.js", "/cuts/a.png", "/rows/x/y.png", "/api/answer", "/_pa.js"):
        assert not paths.private_path(p), p


def test_the_replay_reads_a_picture_through_the_reader_hook(tmp_path):
    sys.path.insert(0, str(ROOT / "host"))
    import replay_pymupdf
    old = replay_pymupdf.READ
    try:
        replay_pymupdf.READ = lambda h: b"from-hook-" + h.encode()
        assert replay_pymupdf._bytes({"blob": "abc"}) == b"from-hook-abc"
    finally:
        replay_pymupdf.READ = old


@pytest.mark.skipif(not (HOST / "src").exists(), reason="no host build here (python tools/build_host.py)")
def test_the_pictures_are_static_files_and_the_program_holds_none():
    blobs = list((HOST / "public" / "_p").glob("*.bin"))
    assert len(blobs) > 100
    assert not (HOST / "src" / "data" / "paper" / "blob").exists()
    assert not list((HOST / "src").rglob("*.bin"))
    import hashlib
    for f in blobs[:20]:  # each name is 24 hex of 24 hex of the sha256 of its bytes (96 bits): nobody can guess one
        assert len(f.stem) >= 24 and hashlib.sha256(f.read_bytes()).hexdigest().startswith(f.stem)


def test_no_bytecode_folder_goes_into_the_pack(tmp_path):
    from tools import host_dev
    (tmp_path / "src" / "engine" / "__pycache__").mkdir(parents=True)
    (tmp_path / "src" / "engine" / "__pycache__" / "a.pyc").write_bytes(b"x")
    (tmp_path / "src" / "__pycache__").mkdir()
    host_dev.clean_pack(tmp_path)
    assert not list(tmp_path.rglob("__pycache__"))


def test_the_direct_check_tries_every_p_trick():
    from tools import host_rehearse
    rel, paths = host_rehearse.direct_paths()
    p_names = [r for r in rel if r.startswith("_p/")]
    if (HOST / "public" / "_p").exists():
        assert p_names
        name = p_names[0][3:]
        for want in (f"/_p/{name}", f"/_p%2F{name}", f"/_p%2f{name}", f"//_p/{name}", f"/_p//{name}", f"/_P/{name}",
                     f"/_p./{name}", f"/_p../{name}", f"/%5Fp/{name}", f"/_p/{name}.", f"/_p/{name.upper()}",
                     "/_p", "/_p/"):
            assert want in paths, want


def test_the_judge_walk_uses_its_own_made_up_key_and_its_own_files(monkeypatch, tmp_path):
    from tools import host_rehearse
    seen = {}

    class Done:
        returncode = 0
        stdout = stderr = ""

    def run(cmd, **kw):
        seen["cmd"], seen["env"] = cmd, kw["env"]
        out = next(a[6:] for a in cmd if a.startswith("--out="))
        Path(out).write_text(json.dumps({"walks": [{"door": "judge", "why": "no_key", "result": "paused: no_key",
                                                    "dollars": 0.0}]}), encoding="utf-8")
        key = Path(kw["env"]["NEBIUS_KEY_FILE"])
        seen["key"] = key.read_text(encoding="utf-8").strip()
        return Done()
    monkeypatch.setattr(subprocess, "run", run)
    got = host_rehearse.check_judge_walk("the-code")
    assert got["why"] == "no_key"
    assert seen["key"].startswith("made-up-")  # a made-up key: the host has none, so no call can be paid
    assert any(a.startswith("--shots=") and "dist" in a for a in seen["cmd"])  # pictures go to dist, not docs
    assert "--expect-paused=no_key" in seen["cmd"]

    class Failed(Done):
        returncode = 2
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: Failed())
    with pytest.raises(SystemExit, match="walk"):
        host_rehearse.check_judge_walk("the-code")
