"""Run the built host program (dist/host) with the local host tool (`pywrangler dev`), no window, no deploy.

    python tools/host_dev.py selftest   -> results/host/host-messages.json, compared with results/host/pc-messages.json
    python tools/host_dev.py serve      -> keeps it up on http://127.0.0.1:8798/ until Ctrl+C
    python tools/host_dev.py walk       -> ONE live walk through it (tools/walk.py --only=1), then stops it

It stops the whole process tree by its id when it ends. It also reads the program's whole size from the tool's own
module table ("Total") and writes it to results/host/size.json.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = ROOT / "dist" / "host"
OUT = ROOT / "results" / "host"
PORT = 8798


def clean_pack(host=HOST):
    """No bytecode folder goes into the program (a run of its code in plain Python on this PC writes them)."""
    import shutil
    for d in sorted((host / "src").rglob("__pycache__"), reverse=True):
        shutil.rmtree(d)


def start(selftest=False, key=None, extra=(), open_door=True):
    """extra: more local switches, such as "OWN_MANUAL=1".
    open_door=False: the doors as on the real host (tools/host_rehearse.py)."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    clean_pack()
    lines = [f"SELFTEST={'1' if selftest else '0'}"] + (["LOCAL_OPEN=1"] if open_door else []) + list(extra)
    if key:
        lines.append(f"NEBIUS_API_KEY={key}")
    (HOST / ".dev.vars").write_text("\n".join(lines) + "\n", encoding="utf-8")  # git ignores .dev.vars and dist/
    log = open(OUT / "dev.log", "w", encoding="utf-8")
    p = subprocess.Popen(["uv", "run", "pywrangler", "dev", "--port", str(PORT), "--ip", "127.0.0.1"], cwd=HOST,
                         stdout=log, stderr=subprocess.STDOUT, env=env, creationflags=0x08000000)
    for _ in range(150):
        time.sleep(2)
        if "Ready on" in (OUT / "dev.log").read_text(encoding="utf-8", errors="replace"):
            return p
        if p.poll() is not None:
            break
    stop(p)
    raise SystemExit("the local host did not start; see results/host/dev.log")


def stop(p):
    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    (HOST / ".dev.vars").unlink(missing_ok=True)


def size():
    """The tool's own table: 'Total (N modules) | | X KiB'."""
    text = (OUT / "dev.log").read_text(encoding="utf-8", errors="replace")
    m = re.search(r"Total \((\d+) modules\)\s*│\s*│\s*([\d.]+) KiB", text)
    v = re.search(r"Vendored Modules\s*│\s*│\s*([\d.]+) KiB", text)
    out = {"modules": int(m[1]), "total_mib": round(float(m[2]) / 1024, 2), "vendored_mib": round(float(v[1]) / 1024, 2) if v else None}
    (OUT / "size.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def get(path, timeout=600):
    return urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=timeout).read()


def selftest():
    OUT.mkdir(parents=True, exist_ok=True)
    p = start(selftest=True)
    try:
        print("size", size())
        host = json.loads(get("/selftest"))
    finally:
        stop(p)
    (OUT / "host-messages.json").write_text(json.dumps(host, indent=1), encoding="utf-8")
    pc = json.loads((OUT / "pc-messages.json").read_text(encoding="utf-8"))
    bad = [r for r in pc if pc[r] != host.get(r)]
    n = sum(len(v["sent"]) for v in pc.values())
    print(f"{len(pc)} rows, {n} messages on the PC; rows that differ on the host: {bad or 'none'}")
    for r in bad:
        print(r, "pc", {k: (len(v) if k == "sent" else v) for k, v in pc[r].items()},
              "host", {k: (len(v) if k == "sent" else v) for k, v in (host.get(r) or {}).items()})
    return 0 if not bad else 1


def serve():
    sys.path.insert(0, str(ROOT))
    from tools.first_test import read_key
    OUT.mkdir(parents=True, exist_ok=True)
    p = start(key=read_key())
    print(f"http://127.0.0.1:{PORT}/  size {size()}", flush=True)
    try:
        while p.poll() is None:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        stop(p)


def walk():
    """ONE live walk through the host program: tools/walk.py with --base, then the host is stopped."""
    sys.path.insert(0, str(ROOT))
    from tools.first_test import read_key
    OUT.mkdir(parents=True, exist_ok=True)
    p = start(key=read_key())
    try:
        print("size", size(), flush=True)
        args = sys.argv[2:] or ["--only=1"]
        return subprocess.run([sys.executable, str(ROOT / "tools" / "walk.py"), f"--base=http://127.0.0.1:{PORT}/", *args],
                              cwd=ROOT).returncode
    finally:
        stop(p)


def own():
    """The host with "add your own manual" on: first the $0 checks of the door (the switch
    off says so; a page that is not a real PNG is refused with one plain line), then tools/own_walk.py --base on the
    rows given (live, its money rules)."""
    import base64
    sys.path.insert(0, str(ROOT))
    from tools.first_test import read_key
    OUT.mkdir(parents=True, exist_ok=True)
    ask = {"inverter": {"brand": "Fox ESS", "model": "H1"}, "battery": {"brand": "BSL Battery", "model": "B-LFP48-100E"},
           "confirm": {"row": None},
           "own": {"a": {"pages": 3, "sent": [{"n": 1, "w": 595, "h": 842, "lines": [], "ocr": [],
                                              "png": base64.b64encode(b"GIF89a not a png").decode()}]}}}

    def post(body):
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/answer", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req, timeout=120).read())
    p = start()
    try:
        off = post(ask)
    finally:
        stop(p)
    p = start(key=read_key(), extra=["OWN_MANUAL=1", "OWN_HIDE_HELD=1"])
    try:
        print("size", size(), flush=True)
        refused = post(ask)
        print("switch off:", off.get("state"), "|", off.get("why"))
        print("not a PNG:", refused.get("state"), "|", refused.get("why"), flush=True)
        if off.get("state") != "own_off" or refused.get("state") != "own_refused":
            return 1
        args = sys.argv[2:]
        if not args:
            return 0
        return subprocess.run([sys.executable, str(ROOT / "tools" / "own_walk.py"), f"--base=http://127.0.0.1:{PORT}/",
                               *args], cwd=ROOT).returncode
    finally:
        stop(p)


if __name__ == "__main__":
    sys.exit({"selftest": selftest, "serve": serve, "walk": walk, "own": own}[sys.argv[1]]())
