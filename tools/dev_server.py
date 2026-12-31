"""A local test server for the real page (app/index.html), on this PC only. No key, no paid call.

It runs the real engine (engine.serve.Server with engine.confirm) behind one route, POST /api/answer, and serves
the page and the row pictures. The paid part is replaced: the notes check gets a stand-in reply ("no note limits
this pair"), so a yes on these screens is the code's yes without the notes question. The page says so in its
work line. The saved real pin reply of Victron and Deye (data/saved-replies) is used when that pair is asked, so the pin screen can be seen.

    python tools/dev_server.py            # http://127.0.0.1:8765/
    python tools/dev_server.py --port 9000
"""
import argparse
import json
import os
import sys
import tempfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import confirm  # noqa: E402
from engine.ask import WIRING_RULES  # noqa: E402
from engine.witness import PICTURE_QUESTION  # noqa: E402
from engine.serve import Server  # noqa: E402
from tools.first_test import lists_for  # noqa: E402
from tools.practice_ports import PRACTICE_DOCS  # noqa: E402


def register_present():
    """The practice manuals (Luxpower LXP 3-6K, Victron GX, BYD HVS), so their saved replies can be shown: each only when
    its file is on this computer. A fresh copy does not download them, and there such a pair says "No manual"."""
    from engine import cable, docs
    for doc, (path, side, maker, models) in PRACTICE_DOCS.items():
        if (docs.RAW / path).exists():
            docs.FILES[doc] = path
            cable.COVERS[doc] = (side, maker, models)


register = register_present  # the tools call it by this name
register_present()

APP = ROOT / "app"
ROWS = ROOT / "data" / "raw" / "rows"


def saved_wiring():
    """Real model replies to the pin question, saved by tools/practice_ports.py: {(inverter doc, battery doc): text}.
    The newest reply for a pair wins."""
    out, maps = {}, {}
    for f in sorted((ROOT / "data" / "saved-replies").glob("*.json")):  # the one reply that goes in the public copy
        r = json.loads(f.read_text(encoding="utf-8"))
        out[tuple(r["docs"])] = r["raw_text"]
    files = sorted((ROOT / "results" / "practice-ports").glob("*.jsonl")) + \
        sorted((ROOT / "results" / "cable-test").glob("live-*.jsonl"))
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)["out"]
            docs_sent = list((r.get("pages_sent") or {}).keys())
            if len(docs_sent) == 2 and r.get("raw_text"):
                out[tuple(docs_sent)] = r["raw_text"]
                if '"map"' in r["raw_text"]:
                    maps[tuple(docs_sent)] = r["raw_text"]
    out.update(maps)  # local stand-in only: a saved reply that drew a map is shown before a later silent one
    return out


class StandInNotes:
    """Stands in for the paid calls: the notes question gets "no note limits the pair"; the pin question gets the
    saved real reply for the same two manuals, or "papers_silent" if none is saved. The code's own checks still run."""
    def __init__(self):
        self.wiring = saved_wiring()
        self.missed = None  # "first": no saved reply to the pin question; "second": no saved second look

    def chat(self, model, messages, extra=None, **kw):
        first = messages[0].get("content") if messages else None
        if isinstance(first, list) and any(c.get("text") == PICTURE_QUESTION for c in first if isinstance(c, dict)):
            # The second look at a picture table: no saved reply here, so it copies no cell, and the code says unsure.
            self.missed = self.missed or "second"
            return {"text": json.dumps({"rows": []}), "cost": {"dollars": 0.0}, "cut": False}
        if messages and messages[0].get("content") == WIRING_RULES:
            heads = [c["text"] for c in messages[1]["content"] if c.get("type") == "text" and "manual (doc " in c["text"]]
            docs_sent = tuple(h.split("(doc ")[1].rstrip("):") for h in heads)
            if docs_sent not in self.wiring:
                self.missed = "first"
            text = self.wiring.get(docs_sent, json.dumps({"a_ports": [], "b_ports": [], "wires_answer": "papers_silent",
                                                          "wires": None, "notes": "no saved reply for these manuals"}))
            return {"text": text, "cost": {"dollars": 0.0}, "cut": False}
        if os.environ.get("LOCAL_NOTES_REPLY"):  # a made up notes reply, for tests/test_note_safety.py only
            return {"text": Path(os.environ["LOCAL_NOTES_REPLY"]).read_text(encoding="utf-8"), "cost": {"dollars": 0.0},
                    "cut": False}
        return {"text": json.dumps({"row_marks": [], "effect": "none", "note_words": None}),
                "cost": {"dollars": 0.0}, "cut": False}


def key(pair):
    return (pair["inverter"]["brand"].lower(), pair["inverter"]["model"].lower(),
            pair["battery"]["brand"].lower(), pair["battery"]["model"].lower())


if os.environ.get("LOCAL_EXTRA_NOTE"):  # a made up lettered note for one list, for tests/test_note_safety.py only
    from engine import notes as _notes
    _extra = json.loads(Path(os.environ["LOCAL_EXTRA_NOTE"]).read_text(encoding="utf-8"))
    _collect = _notes.collect_notes
    _notes.collect_notes = lambda doc_id: _collect(doc_id) + ([dict(_extra)] if doc_id == _extra["doc"] else [])


CLIENT = None  # tools/walk.py sets the real Nebius client here: real calls, metered by its own ledger


OWN_MANUAL = os.environ.get("OWN_MANUAL") == "1"  # the local switch: "add your own manual"
OWN_HIDE_HELD = os.environ.get("OWN_HIDE_HELD") == "1"  # for the job's measures only: no side reads a manual we hold


def confirmed(pair, row, own=None):
    if own is not None or OWN_HIDE_HELD:
        from engine import own as own_mod
        with own_mod.session(own or {}) as ids:
            read = own_mod.reader(ids, hide_held=OWN_HIDE_HELD)
            client = CLIENT if CLIENT is not None else StandInNotes()
            before = client.meter.total()["dollars"] if CLIENT is not None else 0.0
            out = (confirm.answer_no_list(client, pair, lists_for(pair), reader=read) if row is None else
                   confirm.answer_confirmed(client, pair, lists_for(pair), row["ref"], reader=read))
            if CLIENT is None:
                out["stand_in"] = "pin question not asked (local test server, no call)"
                return out, 0.0
            return out, CLIENT.meter.total()["dollars"] - before
    if CLIENT is not None:  # live: the same two steps with real calls (tools/walk.py)
        before = CLIENT.meter.total()["dollars"]
        out = (confirm.answer_no_list(CLIENT, pair, lists_for(pair)) if row is None else
               confirm.answer_confirmed(CLIENT, pair, lists_for(pair), row["ref"]))
        return out, CLIENT.meter.total()["dollars"] - before
    stand = StandInNotes()
    if row is None:  # the cable question when no list names the pair (step 5); the stand-in gives no pins
        out = confirm.answer_no_list(stand, pair, lists_for(pair))
        out["stand_in"] = "pin question: saved real reply (local test server, no call)"
        return no_saved(out, stand), 0.0
    out = confirm.answer_confirmed(stand, pair, lists_for(pair), row["ref"])
    out["stand_in"] = "notes question not asked, pin question from a saved real reply (local test server, no call)"
    return no_saved(out, stand), 0.0


NO_SAVED = "This copy has no saved reading of these two manuals, so it draws no cable here. A live answer reads them."
NO_SECOND = "This copy has no saved second reading for this pair, so it draws no cable here. A live answer reads it."


def no_saved(out, stand):
    """Local copy only: where the stand-in had no saved reply, the page says so, never what a reader "found"."""
    v = out.get("cable_view") or {}
    if stand.missed == "first" and v.get("kind") != "map":
        out["cable_view"] = {"kind": "no_saved", "text": NO_SAVED}
    elif stand.missed == "second" and v.get("kind") == "unsure":
        out["cable_view"] = {"kind": "no_saved", "text": NO_SECOND}
    return out


def make_server():
    # LOCAL_DAY_CAP: a day cap for a local test run only, set in the environment (the public cap in
    # engine/serve.py stays as it is); unset, the public cap holds here too
    cap = {"public_daily_cap": float(os.environ["LOCAL_DAY_CAP"])} if os.environ.get("LOCAL_DAY_CAP") else {}
    # LOCAL_JUDGE_CODE and LOCAL_PUBLIC_FIRST_DAY: a made up judge code and a closed public door, for the judge link
    # test (tests/test_judge_link.py) only; unset, the local page has no judge door and an open public door
    import datetime as dt
    first = os.environ.get("LOCAL_PUBLIC_FIRST_DAY")
    days = {"public_first_day": dt.date.fromisoformat(first), "public_last_day": dt.date(2099, 12, 31)} if first else \
        {"public_first_day": None, "public_last_day": None}
    return Server(Path(tempfile.mkdtemp()) / "spend.jsonl", saved_runs={}, live_fn=None, clock=__import__("time").time,
                  judge_code=os.environ.get("LOCAL_JUDGE_CODE") or None, **days, per_visitor_per_hour=1000,  # local only
                  find_rows=lambda p: confirm.find_rows(p, lists_for(p)), confirm_fn=confirmed, **cap)


SERVER = None
CUTS = ROOT / "data" / "raw" / "cuts"  # the cuts of the makers' pages (a test points it at a fresh folder)


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        path = path.split("?", 1)[0].split("#", 1)[0]
        if path.startswith("/cuts/"):
            return str(CUTS / path[len("/cuts/"):])
        if path.startswith("/rows/"):
            return str(ROWS / path[len("/rows/"):])
        return str(APP / (path.lstrip("/") or "index.html"))

    def log_message(self, fmt, *args):
        pass

    def do_POST(self):
        if self.path != "/api/answer":
            self.send_error(404)
            return
        size = int(self.headers.get("Content-Length", 0))
        if size > 100 * 1024 * 1024:  # the host's own limit on a request (Cloudflare Workers, free plan)
            self.send_error(413)
            return
        body = json.loads(self.rfile.read(size) or b"{}")
        pair = {"id": "web", "inverter": body.get("inverter") or {}, "battery": body.get("battery") or {}}
        if not all(str(pair[s].get(k, "")).strip() for s in ("inverter", "battery") for k in ("brand", "model")):
            out = {"state": "bad_ask", "why": "type the brand and the model of both boxes"}
        else:
            from host.flow import own_request
            own, out = own_request(body, OWN_MANUAL)
            if out is None:
                out = SERVER.answer(self.client_address[0], pair, code=self.headers.get("X-Judge-Code"),
                                    confirm=body.get("confirm"), own=own)
            if OWN_MANUAL:
                out["own_manual"] = True  # the page offers the file box only when the server says so
        data = json.dumps(out, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    global SERVER
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    SERVER = make_server()
    httpd = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print(f"http://127.0.0.1:{a.port}/", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
