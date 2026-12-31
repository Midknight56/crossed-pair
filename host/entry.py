"""The host program. The plain Worker hands every call to ONE Durable Object, always the same
name, so the money is counted in one place. The engine is the same code as on the PC; the papers are answered from
the record made on the PC (replay_pymupdf.py). Keys: NEBIUS_API_KEY and CROSSED_PAIR_JUDGE_CODE come from secrets."""
import json
import sys
import time
from pathlib import Path

from workers import DurableObject, Response, WorkerEntrypoint

import boot  # noqa: E402  (the papers from the record, the engine's lists; also used on the PC by tools/host_local.py)

DATA, SETUP = boot.DATA, boot.SETUP
from engine.client import CostMeter, NebiusClient  # noqa: E402
from engine.serve import PRIOR_SPEND_DOLLARS, SpendLedger  # noqa: E402

import flow  # noqa: E402
import replay_pymupdf  # noqa: E402
from paths import private_path  # noqa: E402


class _Reply:
    def __init__(self, status, text):
        self.status_code, self.text = status, text

    def json(self):
        return json.loads(self.text)


class HostClient(NebiusClient):
    """The same client, but the call goes out through the host's fetch (no sockets here)."""

    def __init__(self, api_key):
        self.key = api_key
        self.meter = CostMeter()
        self.ledger = None
        self.alias = {}
        self.min_interval = 0.0
        self.retry_waits = (5, 15)
        self.label = "Token Factory"
        self.json_mode = True
        self._last = 0.0
        self.calls = []
        self.extra = {}

    def _post(self, body):
        from js import Object, fetch
        from pyodide.ffi import run_sync, to_js
        from engine.client import BASE_URL
        waits = list(self.retry_waits)
        while True:
            opts = to_js({"method": "POST", "body": json.dumps(body),
                          "headers": {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}},
                         dict_converter=Object.fromEntries)
            r = run_sync(fetch(BASE_URL.rstrip("/") + "/chat/completions", opts))
            text = run_sync(r.text())
            if r.status in self.RETRY_CODES and waits:
                time.sleep(waits.pop(0))
                continue
            return _Reply(r.status, text)


class HostLedger(SpendLedger):
    """The money rows live in the Durable Object's own SQLite store, not in a file."""

    def __init__(self, sql, **kw):
        # the host's rows start empty: the hard stop must also see our tests' earlier spend
        super().__init__("/tmp/spend-unused.jsonl", prior_spend=PRIOR_SPEND_DOLLARS, **kw)
        self.sql = sql
        sql.exec("CREATE TABLE IF NOT EXISTS spend (row TEXT NOT NULL)")
        self.rows = [json.loads(r.row) for r in sql.exec("SELECT row FROM spend").toArray()]

    def add(self, dollars, t, who, door="public", share=None):
        from engine.serve import _day
        row = {"t": t, "day": _day(t), "dollars": dollars, "who": who, "door": door, "share": share or door}
        self.rows.append(row)
        self.sql.exec("INSERT INTO spend (row) VALUES (?)", json.dumps(row))


def _response(data, status=200, kind="application/json; charset=utf-8"):
    return Response(data if isinstance(data, (bytes, str)) else json.dumps(data, ensure_ascii=False), status=status,
                    headers={"Content-Type": kind, "Cache-Control": "no-store"})


class PairEngine(DurableObject):
    def __init__(self, ctx, env):
        super().__init__(ctx, env)
        self.server = None
        replay_pymupdf.READ = self._picture

    def _picture(self, name):
        """One page picture the AI reads, by its name (24 hex of the sha256 of its bytes), from the static files under /_p/.
        Only this code reads them: every address under /_p is answered 404 (private_path)."""
        from pyodide.ffi import run_sync
        r = run_sync(self.env.ASSETS.fetch(f"https://assets.local/_p/{name}.bin"))  # the runtime's own Response
        if r.status != 200:
            raise replay_pymupdf.NotPacked(name)
        return bytes(run_sync(r.bytes()))

    def _server(self):
        if self.server is None:
            key = getattr(self.env, "NEBIUS_API_KEY", None)
            code = getattr(self.env, "CROSSED_PAIR_JUDGE_CODE", None)
            self.client = HostClient(str(key)) if key else None
            # PUBLIC_FIRST_DAY: the setting that keeps live AI for judges only until that day (flow.door_days).
            # LOCAL_OPEN: only in .dev.vars of tools/host_dev.py, so a local walk may use the public door before
            # 11 Mar 2027, as tools/dev_server.py does; never set on the real host
            local = flow.door_days(lambda k: getattr(self.env, k, None))
            hide = str(getattr(self.env, "OWN_HIDE_HELD", "")) == "1"  # local measures only (tools/own_walk.py)
            self.server = flow.make_server(self.client, "/tmp/spend-unused.jsonl", time.time, SETUP["LISTS_BY_MAKER"],
                                           SETUP["BYD_FAMILY"], judge_code=str(code) if code else None,
                                           own_hide_held=hide, **local)
            self.server.ledger = HostLedger(self.ctx.storage.sql)
        return self.server

    async def fetch(self, request):
        from urllib.parse import urlparse
        path = urlparse(request.url).path
        if private_path(path):
            return _response({"error": "not found"}, 404)
        if path.startswith("/cuts/") or path.startswith("/rows/"):
            name = path.split("/", 2)[2]
            places = [(boot.PACKED_CUTS, "image/webp"), (boot.MADE_CUTS, "image/png")] if path.startswith("/cuts/") \
                else [(DATA / "raw" / "rows", "image/webp")]
            for base, kind in places:  # packed: WebP under the old .png name; made here: PNG
                f = (base / name).resolve()
                if base.resolve() in f.parents and f.is_file():
                    return _response(f.read_bytes(), kind=kind)
            return _response({"error": "not found"}, 404)
        if path == "/selftest" and str(getattr(self.env, "SELFTEST", "")) == "1":  # local proof only, never deployed on
            return _response(flow.same_messages(SETUP, "/tmp", time.time))
        if path == "/api/answer" and request.method == "POST":
            body = json.loads(await request.text() or "{}")
            pair = {"id": "web", "inverter": body.get("inverter") or {}, "battery": body.get("battery") or {}}
            if not all(str(pair[s].get(k, "")).strip() for s in ("inverter", "battery") for k in ("brand", "model")):
                return _response({"state": "bad_ask", "why": "type the brand and the model of both boxes"})
            on = str(getattr(self.env, "OWN_MANUAL", "")) == "1"  # off until its own secret test passes
            own, refused = flow.own_request(body, on)
            if refused:
                return _response(refused)
            server = self._server()
            visitor = request.headers.get("CF-Connecting-IP") or "local"
            code = request.headers.get("X-Judge-Code") or body.get("judge_code")
            out = server.answer(visitor, pair, code=code, confirm=body.get("confirm"), own=own)
            if on:
                out["own_manual"] = True  # the page offers the file box only when the server says so
            return _response(out)
        return _response({"error": "not found"}, 404)


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        from urllib.parse import urlparse
        if private_path(urlparse(request.url).path):  # the page pictures: no address reaches them
            return _response({"error": "not found"}, 404)
        stub = self.env.PAIR.get(self.env.PAIR.idFromName("one"))
        return await stub.fetch(request)
