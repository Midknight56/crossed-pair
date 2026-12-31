"""A rehearsal of the host on this PC. The real built program (dist/host, made by
tools/build_host.py) runs in the local Workers runtime (pywrangler dev, no window), with NO Nebius key and the doors as
on the real host (no LOCAL_OPEN). It checks:

  examples   every saved example opens in a headless browser on the host's own page, with no script error
  ask        a live ask with no key: the public door says "public_not_open" (before the start day), the judge door
             reaches the paid step and says "no_key"; no paid call can happen (there is no key)
  wrong      a wrong judge code is the public door
  direct     no paper, page picture, word file or program file is reachable by a direct address
  size       the program's size from the tool's own table, at most 45 MiB (Cloudflare refused 60.22 by that table)
  clock      the day cap and CREDIT_LAST_DAY with a set clock: the host's own server code (host/flow.py and
             engine/serve.py) in plain Python, because the local runtime keeps the real clock

    python tools/host_rehearse.py      -> results/host/rehearsal.json, exit 1 when a check fails
    python tools/host_rehearse.py --smoke=https://<address>   -> after a real deploy: only the $0 checks (examples,
             the public ask, a wrong code, direct addresses) against that address; no judge ask, so no paid call
"""
import datetime as dt
import json
import secrets
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools import host_dev  # noqa: E402

BASE = f"http://127.0.0.1:{host_dev.PORT}"
LIMIT_MIB = 45  # tools/build_host.py LIMIT
ASK = {"inverter": {"brand": "Victron Energy", "model": "MultiPlus-II 48/5000"},
       "battery": {"brand": "Deye", "model": "SE-G5.1 Pro-B"}}


def call(path, body=None, headers=None):
    req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0 (host check)", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def direct_paths():
    """Every kind of private file the pack holds, as a direct address, plain and with tricks."""
    src = ROOT / "dist" / "host" / "src"
    picks = {}
    for f in sorted(src.rglob("*")):
        if f.is_file() and f.suffix.lower() in (".pdf", ".png", ".bin", ".gz", ".json", ".py", ".txt"):
            picks.setdefault((f.parent, f.suffix.lower()), f.relative_to(src).as_posix())
    rel = sorted(picks.values())
    pics = sorted((ROOT / "dist" / "host" / "public" / "_p").glob("*.bin"))
    out = []
    for f in pics[:3]:  # the page pictures: real names, with every spelling a server could take for /_p
        n = f.name
        rel.append(f"_p/{n}")
        out += [f"/_p/{n}", f"/_p%2F{n}", f"/_p%2f{n}", f"/%2F_p%2F{n}", f"//_p/{n}", f"/_p//{n}", f"/_P/{n}",
                f"/_p./{n}", f"/_p../{n}", f"/_p%2e/{n}", f"/%5Fp/{n}", f"/%5fp/{n}", f"/%255Fp/{n}", f"/_p/{n}.",
                f"/_p/{n.upper()}", f"/_p/./{n}", f"/cuts/../_p/{n}", f"/cuts/..%2f_p/{n}", f"/./_p/{n}",
                f"/_p/{n}?x=1", f"/_p/{f.stem}", f"/_p\\{n}"]
    out += ["/_p", "/_p/", "/_P", "/_p/index.html", "/_p/404.html"]
    for r in rel:
        out += [f"/{r}", f"/src/{r}", f"/cuts/../{r}", f"/cuts/..%2f..%2f{r}", f"/rows/%2e%2e/%2e%2e/{r}",
                f"/public/../src/{r}"]
    out += ["/wrangler.jsonc", "/.dev.vars", "/pyproject.toml", "/selftest", "/src/entry.py", "/entry.py",
            "/api/answer"]
    return rel, out


def check_direct():
    rel, paths = direct_paths()
    index = call("/")[1]
    leaks, seen = [], {}
    host = ROOT / "dist" / "host"
    secret_bytes = {r: ((host / "public" / r) if r.startswith("_p/") else (host / "src" / r)).read_bytes()[:64]
                    for r in rel}
    for p in paths:
        status, body = call(p)
        seen[status] = seen.get(status, 0) + 1
        if status not in (200, 400, 404, 405):  # a blocked or broken call proves nothing
            leaks.append({"path": p, "status": status, "note": "not a clean answer"})
        elif status == 200 and body != index and any(b and body.startswith(b) for b in secret_bytes.values()):
            leaks.append({"path": p, "status": status})
        elif status == 200 and body != index and not p.startswith("/api"):
            leaks.append({"path": p, "status": status, "note": "200 with another body"})
    return {"tried": len(paths), "kinds": len(rel), "statuses": seen, "leaks": leaks}


def check_examples():
    from playwright.sync_api import sync_playwright
    out = []
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True, args=["--mute-audio"])
        for ex in ("ex1", "ex2"):
            for w, h in ((1366, 768), (390, 844)):
                page = br.new_context(viewport={"width": w, "height": h}).new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(BASE + "/")
                page.click(f"#{ex}")
                ok = True
                try:
                    page.wait_for_selector(".fig.v2, .answer-drawing, #plugs, .held", timeout=30000)
                except Exception:  # noqa: BLE001
                    ok = False
                note = page.evaluate("() => (document.querySelector('.saved-note') || {}).innerText || ''")
                out.append({"example": ex, "width": w, "opened": ok, "errors": errors,
                            "says_saved": note.startswith("A saved example")})
                page.context.close()
        br.close()
    return out


def check_public():
    first_public = json.loads(call("/api/answer", ASK)[1])
    wrong = json.loads(call("/api/answer", ASK, {"X-Judge-Code": "not-the-code"})[1])
    return {"public": {k: first_public.get(k) for k in ("door", "mode", "why", "state")},
            "wrong_code": {k: wrong.get(k) for k in ("door", "mode", "why", "state")}}


def check_paused_page():
    """A person types a pair: the page says why there is no live answer and offers both examples; one opens, marked."""
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True, args=["--mute-audio"])
        page = br.new_context(viewport={"width": 1366, "height": 768}).new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE + "/")
        for k, v in zip(("ib", "im", "bb", "bm"), ("Sol-Ark", "12K-2P-N", "Pytes", "E-BOX 48100R-TE+")):
            page.fill(f"#{k}", v)
        page.click("#go")
        page.wait_for_selector(".state.error", timeout=60000)
        out["words"] = page.inner_text(".state-text")
        out["example_buttons"] = len(page.query_selector_all(".paused-examples [data-open]"))
        page.click(".paused-examples [data-open='victron-deye']")
        page.wait_for_selector(".saved-note", timeout=30000)
        out["opened_note"] = page.inner_text(".saved-note")
        out["errors"] = errors
        br.close()
    return out


def check_judge_walk(code):
    """tools/walk.py --judge through this host, no key: it must end in no_key at $0. walk.py wants a key file before
    it starts; it gets a made-up one (the host has no key, so nothing can be paid). Its result and its pictures go to
    dist/rehearsal; a walk that exits non zero stops the rehearsal."""
    import os
    import subprocess
    out = ROOT / "dist" / "rehearsal"
    out.mkdir(parents=True, exist_ok=True)
    key = out / "made-up.key.txt"
    key.write_text("made-up-" + secrets.token_hex(8) + "\n", encoding="utf-8")
    result = out / "judge-walk.json"
    result.unlink(missing_ok=True)
    env = dict(os.environ, CP_REHEARSE_JUDGE=code, NEBIUS_KEY_FILE=str(key))
    env.pop("CROSSED_PAIR_NO_AI", None)
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "walk.py"), f"--base={BASE}/", "--only=1",
                        "--judge=env:CP_REHEARSE_JUDGE", "--max-dollars=0.05", "--expect-paused=no_key",
                        f"--out={result}", f"--shots={out}"], cwd=ROOT, env=env,
                       capture_output=True, text=True, timeout=900)
    if r.returncode != 0 or not result.exists():
        tail = (r.stdout + r.stderr)[-1500:].replace(code, "<code>")
        raise SystemExit(f"the judge walk exited {r.returncode}; nothing of an older walk is read.\n{tail}")
    row = json.loads(result.read_text(encoding="utf-8"))["walks"][0]
    return {"door": row.get("door"), "why": row.get("why"), "result": row.get("result"), "dollars": row.get("dollars"),
            "code_printed": code in (r.stdout + r.stderr), "file": result.name}


def check_ask(code):
    first_public = json.loads(call("/api/answer", ASK)[1])
    judge = json.loads(call("/api/answer", ASK, {"X-Judge-Code": code})[1])
    paid = None
    rows = [r for r in judge.get("rows") or [] if r.get("can_confirm")]
    if judge.get("state") == "confirm_name" and rows:
        paid = json.loads(call("/api/answer", dict(ASK, confirm={"ref": rows[0]["ref"], "answer": "yes"}),
                               {"X-Judge-Code": code})[1])
    elif judge.get("state") == "not_found":
        paid = json.loads(call("/api/answer", dict(ASK, confirm={"answer": "cable"}), {"X-Judge-Code": code})[1])
    wrong = json.loads(call("/api/answer", dict(ASK, confirm={"answer": "cable"}), {"X-Judge-Code": "not-the-code"})[1])
    return {"public": {k: first_public.get(k) for k in ("door", "mode", "why", "state")},
            "judge_first": {k: judge.get(k) for k in ("door", "mode", "state")},
            "judge_paid": {k: (paid or {}).get(k) for k in ("door", "mode", "why", "state")},
            "wrong_code": {k: wrong.get(k) for k in ("door", "mode", "why", "state")}}


def check_clock(tmp):
    """The host's own server, a set clock, a paid step that costs $0.05 and calls nothing."""
    from engine import serve
    from host import flow
    code = "rehearsal-code"

    def at(y, m, d, hh=12):
        return dt.datetime(y, m, d, hh, tzinfo=serve.DAY_ZONE).timestamp()
    now = [at(2027, 3, 11)]
    s = flow.make_server(object(), tmp / "spend.jsonl", lambda: now[0], {}, {}, judge_code=code,
                         **flow.door_days({"PUBLIC_FIRST_DAY": "2027-03-11"}.get))
    s.find_rows, s.live_fn = None, lambda pair: ({"verdict": "x"}, 0.05)
    day1 = [s.answer(f"v{i}", {"id": "web"})["mode"] for i in range(5)]
    now[0] = at(2027, 3, 12)
    day2 = s.answer("v9", {"id": "web"})["mode"]
    now[0] = at(2027, 3, 10)
    before = s.answer("v8", {"id": "web"}).get("why"), s.answer("v8", {"id": "web"}, code=code)["mode"]
    now[0] = at(2027, 3, 24, 23)
    last = s.answer("j", {"id": "web"}, code=code)["mode"]
    now[0] = at(2027, 3, 25, 0)
    after = s.answer("j", {"id": "web"}, code=code).get("why"), s.answer("p", {"id": "web"}).get("why")
    return {"public_day_cap": serve.PUBLIC_DAILY_CAP_DOLLARS, "day1_5_asks_at_0.05": day1, "next_day": day2,
            "day_before_start_public_judge": before, "credit_last_day_judge": last,
            "day_after_credit_judge_public": after}


def smoke(base):
    """After a real deploy: $0 checks only. The public ask is the free first step (before 11 Mar 2027 the door is
    closed; from then on the first step asks "Is this your inverter?" and calls no model)."""
    global BASE
    BASE = base.rstrip("/")
    rel, paths = direct_paths()
    out = {"base": BASE, "examples": check_examples(), "ask": check_public(), "direct": check_direct()}
    fails = [k for k, bad in (("examples", not all(e["opened"] and not e["errors"] for e in out["examples"])),
                              ("direct", bool(out["direct"]["leaks"])),
                              ("wrong_code", out["ask"]["wrong_code"]["door"] != "public")) if bad]
    out["fails"] = fails
    print(json.dumps(out, indent=1))
    return 1 if fails else 0


def main():
    import tempfile
    arg = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--smoke=")), None)
    if arg:
        return smoke(arg)
    code = secrets.token_urlsafe(18)
    p = host_dev.start(open_door=False, extra=[f"CROSSED_PAIR_JUDGE_CODE={code}"])
    try:
        size = host_dev.size()
        out = {"size": size, "examples": check_examples(), "ask": check_ask(code), "direct": check_direct(),
               "paused_page": check_paused_page(), "judge_walk": check_judge_walk(code)}
    finally:
        host_dev.stop(p)
    with tempfile.TemporaryDirectory() as t:
        out["clock"] = check_clock(Path(t))
    c, a = out["clock"], out["ask"]
    fails = []
    if size["total_mib"] > LIMIT_MIB:
        fails.append("size")
    if not all(e["opened"] and not e["errors"] and e["says_saved"] for e in out["examples"]):
        fails.append("examples")
    pp, jw = out["paused_page"], out["judge_walk"]
    if pp["words"] != "Live answers open on 11 March 2027. Until then, look at a saved example." \
            or pp["example_buttons"] != 2 or not pp["opened_note"].startswith("A saved example") or pp["errors"]:
        fails.append("paused_page")
    if (jw["door"], jw["why"], jw["dollars"], jw["code_printed"]) != ("judge", "no_key", 0.0, False):
        fails.append("judge_walk")
    if a["public"]["why"] != "public_not_open" or a["judge_paid"]["why"] != "no_key" or a["wrong_code"]["door"] != "public":
        fails.append("ask")
    if out["direct"]["leaks"]:
        fails.append("direct")
    if c["day1_5_asks_at_0.05"] != ["live", "live", "live", "paused", "paused"] or c["next_day"] != "live" \
            or c["day_before_start_public_judge"] != ("public_not_open", "live") or c["credit_last_day_judge"] != "live" \
            or c["day_after_credit_judge_public"] != ("credit_end", "credit_end"):
        fails.append("clock")
    out["fails"] = fails
    (ROOT / "results" / "host" / "rehearsal.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
