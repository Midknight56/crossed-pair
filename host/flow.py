"""The app's own steps, the same on this PC and on the host: the list step, "yes" to the first row (or the cable
question when no row may be confirmed), then the answer. Used by the host program and by its proof that it sends
the AI the same messages, byte for byte, as the PC version."""
import hashlib
import json


def lists_for(pair, by_maker, byd_family):
    """The same rule as tools/first_test.py lists_for."""
    ids = []
    for side in ("inverter", "battery"):
        for lid in by_maker.get(pair[side]["brand"].lower(), []):
            fam = byd_family.get(lid)
            if fam and side == "battery" and not any(f in pair["battery"]["model"].upper() for f in fam):
                continue
            if lid not in ids:
                ids.append(lid)
    return ids


def make_server(client, ledger_path, clock, by_maker, byd_family, own_hide_held=False, **kw):
    """own_hide_held: a local switch for the own manual measures only (every side reads the person's
    file, none a manual we hold); never set on the real host."""
    from engine import confirm
    from engine.serve import Server

    def lists(p):
        return lists_for(p, by_maker, byd_family)

    def confirmed(pair, row, own=None):
        before = client.meter.total()["dollars"]
        if own is None and not own_hide_held:
            out = (confirm.answer_no_list(client, pair, lists(pair)) if row is None else
                   confirm.answer_confirmed(client, pair, lists(pair), row["ref"]))
            return out, client.meter.total()["dollars"] - before
        from engine import own as own_mod
        with own_mod.session(own or {}) as ids:
            read = own_mod.reader(ids, hide_held=own_hide_held)
            out = (confirm.answer_no_list(client, pair, lists(pair), reader=read) if row is None else
                   confirm.answer_confirmed(client, pair, lists(pair), row["ref"], reader=read))
        return out, client.meter.total()["dollars"] - before

    return Server(ledger_path, saved_runs={}, live_fn=None, clock=clock, find_rows=lambda p: confirm.find_rows(p, lists(p)),
                  confirm_fn=confirmed, live_off=client is None, **kw)


def door_days(get):
    """The public door's first live day from the host's setting
    PUBLIC_FIRST_DAY (an ISO date). Before it only the judge code reaches live AI. Not set, or not a date: the built-in
    day (engine.serve.PUBLIC_FIRST_DAY), so a typing slip never opens it. LOCAL_OPEN=1 is written only into the local
    .dev.vars by tools/host_dev.py and opens it for local tests. get: the environment's getter."""
    import datetime as dt
    from engine.serve import PUBLIC_FIRST_DAY
    if str(get("LOCAL_OPEN") or "") == "1":
        return {"public_first_day": None, "public_last_day": None}
    try:
        return {"public_first_day": dt.date.fromisoformat(str(get("PUBLIC_FIRST_DAY") or "").strip())}
    except ValueError:
        return {"public_first_day": PUBLIC_FIRST_DAY}


def own_request(body, enabled):
    """(own, None) for a request that adds a person's file, (None, reply) when it may not, (None, None) for any other
    request. enabled: the local switch."""
    if not isinstance(body, dict) or not body.get("own"):
        return None, None
    if not enabled:
        return None, {"state": "own_off", "why": "Adding your own manual is not open yet."}
    from engine import own as own_mod
    try:
        return own_mod.parse(body["own"]), None
    except own_mod.Refused as e:
        return None, {"state": "own_refused", "why": str(e)}


def walk(server, visitor, pair):
    """Both steps of the page: returns the last reply."""
    first = server.answer(visitor, pair)
    rows = first.get("rows") or []
    yes = next((r for r in rows if r.get("can_confirm")), None)
    if yes is not None:
        return server.answer(visitor, pair, confirm={"ref": yes["ref"], "answer": "yes"})
    if first.get("cable_question") or first.get("state") in ("not_found", "confirm"):
        return server.answer(visitor, pair, confirm={"answer": "cable", "refused": []})
    return first


class StubClient:
    """No AI call: every question gets the same saved real reply, and each message list is written down as a hash."""

    def __init__(self, reply):
        from engine.client import CostMeter
        self.reply = reply
        self.meter = CostMeter()
        self.sent = []

    def chat(self, model, messages, **kw):
        self.sent.append(hashlib.sha256(json.dumps([model, messages], sort_keys=True).encode("utf-8")).hexdigest())
        return {"text": self.reply, "cost": 0.0, "cut": False, "raw": None}


def same_messages(setup, tmp_dir, clock):
    """{row id: [hash of each message list sent]} for the app rows, with no AI call."""
    from pathlib import Path
    out = {}
    for rid, r in setup["ROWS"].items():
        client = StubClient(setup["REPLIES"].get(rid, "{}"))
        server = make_server(client, Path(tmp_dir) / f"stub-{rid}.jsonl", clock, setup["LISTS_BY_MAKER"],
                             setup["BYD_FAMILY"], judge_code=None, public_first_day=None, public_last_day=None,
                             per_visitor_per_hour=1000)
        last = walk(server, "selftest", r["pair"])
        ans = last.get("answer") or {}
        view = ans.get("cable_view") or {}
        row = ans.get("row_view") or {}
        out[rid] = {"sent": client.sent, "state": last.get("state") or last.get("mode"), "view": view.get("kind"),
                    "caption": view.get("caption"), "row_picture": row.get("picture") or row.get("error"),
                    "papers": [p.get("picture") for p in view.get("papers") or []]}
    return out
