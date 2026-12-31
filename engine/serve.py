"""The server side of the app, before any page: who may get a live answer, and what it may cost.

Why it must stop by itself: Nebius bills the card on file when the balance goes negative, and its budgets
only warn. So the app's own cap keeps the balance above zero.
At a cap it serves a saved real run (an answer the model really gave earlier), never an invented one.

Two doors. The rules ask that judges can test the
Project "without any restriction" until judging ends (9 Apr 2027, 1:00 PM Pacific). So:
  judge door   a request with the right judge code. Live, no daily cap, no limit per visitor; it waits for a
               live slot. When the judge share is spent, it takes from what is left of the public share (no
               daily cap for a judge). A saved run only when both are spent or the hard stop is reached.
  public door  no code, or a wrong one. Live under the public daily cap, then a saved real run. It never takes
               judge money: public spend + judge overflow stays inside the public share.

Money, in dollars. One free credit, shared with our other work on the same account; the split (20 Dec 2026):
  FREE_CREDIT_DOLLARS        25.00  the whole Token Factory credit, shared with our other work
  TEST_BUDGET_DOLLARS         6.25  this entry's tests, metered by engine.client.Ledger
  PUBLIC_BUDGET_DOLLARS       6.25  this entry's live app: judge share + public share
  JUDGE_SHARE_DOLLARS         4.00  judge door
  PUBLIC_SHARE_DOLLARS        2.25  public door; 4.00 + 2.25 = 6.25
  LIVE_DAYS                  14     the public door is live 11 Mar to 24 Mar 2027 only, UTC-5 days
                                    (25 Dec 2026); before and after it serves saved real runs. Judges: any day.
  PUBLIC_DAILY_CAP_DOLLARS    0.16  14 x 0.16 = 2.24, inside 2.25; one cap per UTC-5 day
  HARD_STOP_DOLLARS          12.00  this entry's tests and app together; never passed, by either door
  CREDIT_LAST_DAY       2027-03-24  UTC-5 time. Builder terms C.2: credits "expire 90 days from the date of
                                    issuance"; credit applied 25 Dec 2026, so the worst case end is 25 Mar 2027.
                                    After this day both doors serve saved real runs (why: credit_end), no paid call.
                                    It moves only by a decision, never by code.
The numbers are first picks; they are set again when the first test gives the real cost of one answer.

The judge code comes only from the environment variable CROSSED_PAIR_JUDGE_CODE (a server secret; the repo
is public, so the code is never in it). Not set: the judge door is closed and one warning is logged. The code
travels in the X-Judge-Code header or the JSON body's "judge_code", never in the query string; a page can take
it from the part of its address after "#" (never sent to a server) or from a small box, and send it in the header.
"""
import datetime as _dt
import hashlib
import hmac
import json
import logging
import os
import threading
from pathlib import Path

log = logging.getLogger("crossed_pair.serve")

FREE_CREDIT_DOLLARS = 25.00       # one free credit, shared with our other work
TEST_BUDGET_DOLLARS = 6.25        # 25.00 / 4
PUBLIC_BUDGET_DOLLARS = 6.25      # 25.00 / 4; the app's money, both doors
JUDGE_SHARE_DOLLARS = 4.00
PUBLIC_SHARE_DOLLARS = 2.25       # 6.25 - 4.00
PUBLIC_FIRST_DAY = _dt.date(2027, 3, 11)  # UTC-5 days; the public door only opens at the end
PUBLIC_LAST_DAY = _dt.date(2027, 3, 24)   #. Before and after: saved real runs.
LIVE_DAYS = (PUBLIC_LAST_DAY - PUBLIC_FIRST_DAY).days + 1  # 14
PUBLIC_DAILY_CAP_DOLLARS = 0.16   # 14 x 0.16 = 2.24 <= 2.25; a day is a UTC-5 day
HARD_STOP_DOLLARS = 12.00         # 6.25 + 6.25 = 12.50, less a 0.50 margin
PRIOR_SPEND_DOLLARS = 5.3861      # the tests of Crossed Pair before the host: the sum of its spend ledgers, counted 30 Dec 2026 1:13 AM
#                                    5.3861 + 4.00 + 2.25 = 11.6361 <= 12.00. Raise it after any later test spend.
CREDIT_LAST_DAY = _dt.date(2027, 3, 24)  # UTC-5 time; see the table above
DAY_ZONE = _dt.timezone(_dt.timedelta(hours=-5))  # a day of the doors is a UTC-5 day, all year
LOW_JUDGE_SHARE_DOLLARS = 1.00    # the money report's first line says LOW under this
ESTIMATE_PER_ANSWER = 0.045  # worst case of "auto" thinking ($0.041) plus 10%
PER_VISITOR_PER_HOUR = 5          # live answers per public visitor per hour. My pick. Judges have no such limit.
MAX_LIVE_AT_ONCE = 4              # live model calls running at the same moment. My pick.
SLOTS_KEPT_FOR_JUDGES = 1         # the public door may use only 4 - 1 = 3 of them. My pick.
JUDGE_WAIT_SECONDS = 20.0         # a judge waits this long for a slot, then goes live over the slot limit
WRONG_CODES_PER_HOUR = 10         # more than this from one visitor in one UTC clock hour: their codes are ignored
JUDGE_CODE_ENV = "CROSSED_PAIR_JUDGE_CODE"
JUDGE_CODE_HEADER = "x-judge-code"
JUDGE_CODE_FIELD = "judge_code"


def _day(t):
    # UTC-5 day number (UTC-5, no summer time), so the 14 public days hold exactly 14 day caps
    return int((t - 5 * 3_600) // 86_400)


def _hour(t):
    return int(t // 3_600)   # UTC clock hour number


def _zone_date(t):
    return _dt.datetime.fromtimestamp(t, DAY_ZONE).date()


def public_closed(t, first_day=PUBLIC_FIRST_DAY, last_day=PUBLIC_LAST_DAY):
    """None while the public door gives live answers, else why not: "public_not_open" or "public_closed"."""
    d = _zone_date(t)
    if first_day is not None and d < first_day:
        return "public_not_open"
    if last_day is not None and d > last_day:
        return "public_closed"
    return None


def credit_ended(t, last_day=CREDIT_LAST_DAY):
    """True from 00:00 UTC-5 time on the day after the credit's last day."""
    return _dt.datetime.fromtimestamp(t, DAY_ZONE).date() > last_day


def judge_code_from(headers, body):
    """The code from the X-Judge-Code header or the JSON body. Nothing else is read: never the query string."""
    for k, v in (headers or {}).items():
        if k.lower() == JUDGE_CODE_HEADER and v:
            return v
    if isinstance(body, dict) and body.get(JUDGE_CODE_FIELD):
        return body[JUDGE_CODE_FIELD]
    return None


def money_report(m):
    """The money in lines; the first says LOW when the judge share left is under $1.00."""
    head = "LOW" if m["judge_left"] < LOW_JUDGE_SHARE_DOLLARS else "OK"
    return "\n".join([
        f"{head}: judge share left ${m['judge_left']:.2f} (LOW under ${LOW_JUDGE_SHARE_DOLLARS:.2f})",
        f"judge share used ${m['judge_used']:.2f}, left ${m['judge_left']:.2f}",
        f"judge overflow (judges on leftover public money) ${m.get('judge_overflow', 0.0):.2f}",
        f"public share used ${m['public_used']:.2f} by the public door, left ${m['public_left']:.2f} after the overflow",
        f"public spend today (UTC-5 day) ${m['public_today']:.2f}",
        f"public door live {PUBLIC_FIRST_DAY.isoformat()} to {PUBLIC_LAST_DAY.isoformat()} (UTC-5), "
        f"${PUBLIC_DAILY_CAP_DOLLARS:.2f} a day; outside these days it serves saved runs",
        f"credit last day {CREDIT_LAST_DAY.isoformat()} (UTC-5); after it both doors serve saved runs",
        f"tests and app together ${m['total']:.2f} of the ${m['hard_stop']:.2f} hard stop",
    ])


class SpendLedger:
    """Every live answer's real cost and its door, one JSON line each, kept on disk. Reservations stop many
    visitors at once from all passing a cap: each live call reserves its estimate first, then settles."""

    def __init__(self, path, prior_spend=0.0, judge_share=JUDGE_SHARE_DOLLARS, public_share=PUBLIC_SHARE_DOLLARS,
                 hard_stop=HARD_STOP_DOLLARS):
        self.path = Path(path)
        self.prior_spend = prior_spend  # spend outside this ledger, such as our tests
        self.judge_share = judge_share
        self.public_share = public_share
        self.hard_stop = hard_stop
        self.lock = threading.Lock()
        self.reserved = {"judge": 0.0, "public": 0.0, "overflow": 0.0}  # overflow: a judge on public money
        self.rows = []
        self.fault = None  # set when the file on disk cannot be read: only what this process spent is known
        if self.path.exists():
            try:
                self.rows = [json.loads(x) for x in self.path.read_text(encoding="utf-8").splitlines() if x.strip()]
            except (OSError, ValueError) as e:
                self.fault = f"cannot read the spend ledger {self.path.name}: {type(e).__name__}"
                log.error(self.fault)

    def add(self, dollars, t, who, door="public", share=None):
        # share: whose money paid. A judge row paid from the public share is judge overflow.
        row = {"t": t, "day": _day(t), "dollars": dollars, "who": who, "door": door, "share": share or door}
        self.rows.append(row)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
        except OSError as e:
            log.error("cannot write the spend ledger: %s; the row is kept in memory", type(e).__name__)

    def _used(self, door, day=None, share=None):
        # A row from before the two doors has no door: it counts as public (the old cap was public).
        # A row from before the overflow has no share: it was paid by its own door's share.
        return sum(r["dollars"] for r in self.rows
                   if r.get("door", "public") == door and (day is None or r["day"] == day)
                   and (share is None or r.get("share", r.get("door", "public")) == share))

    def _overflow(self):
        return self._used("judge", share="public")

    def spent_today(self, t, door="public"):
        return self._used(door, _day(t))

    def spent_total(self):
        return self.prior_spend + sum(r["dollars"] for r in self.rows)

    def money(self, t):
        """Judge share used and left, public share used and left, today's public spend, and the total."""
        ju, ov, pu = self._used("judge", share="judge"), self._overflow(), self._used("public")
        return {"judge_used": ju, "judge_left": max(0.0, self.judge_share - ju), "judge_overflow": ov,
                "public_used": pu, "public_left": max(0.0, self.public_share - pu - ov),
                "public_today": self.spent_today(t, "public"),
                "total": self.spent_total(), "hard_stop": self.hard_stop}

    def _public_held(self):
        # public spend, judge overflow, and both their reservations: all of it comes out of the public share
        return self._used("public") + self._overflow() + self.reserved["public"] + self.reserved["overflow"]

    def reserve(self, door, est, t, public_daily_cap):
        """(None, pool) with the estimate held in that pool, or (reason, None) when no live call may start.
        pool is "judge", "overflow" (a judge on what is left of the public share) or "public"."""
        eps = 1e-12
        with self.lock:
            if self.spent_total() + sum(self.reserved.values()) + est > self.hard_stop + eps:
                return "hard_stop", None
            if door == "judge":
                if self._used("judge", share="judge") + self.reserved["judge"] + est <= self.judge_share + eps:
                    pool = "judge"
                elif self._public_held() + est <= self.public_share + eps:
                    pool = "overflow"  # judges first, also on leftover money; no daily cap for a judge
                else:
                    return "judge_share_spent", None
            else:
                if self.fault:
                    return "ledger_fault", None  # a public visitor waits for a saved run; a judge does not
                if self._public_held() + est > self.public_share + eps:
                    return "spend_cap", None
                if self.spent_today(t, "public") + self.reserved["public"] + est > public_daily_cap + eps:
                    return "day_cap", None  # paused words: the page says new ones come tomorrow
                pool = "public"
            self.reserved[pool] += est
            return None, pool

    def settle(self, pool, est, actual, t, who):
        with self.lock:
            self.reserved[pool] = max(0.0, self.reserved[pool] - est)
            if actual:
                door = "public" if pool == "public" else "judge"
                self.add(actual, t, who, door, share="public" if pool == "overflow" else door)


_UNSET = object()
NOT_FOUND_TEXT = "We did not find your inverter on this list."
NO_TO_ROW_TEXT = "You said that this row is not yours."  # after "No": the row was found, the person said no
CONFIRM_QUESTION = "Is this your inverter?"
NO_ROW = {"no_row": True}  # the cable question with no confirmed row (confirm_fn gets None)
NO_ROW_REFUSED = {"no_row": True, "refused": True}  # the same after the person said no to a row that names the pair
REFUSED_TEXT = "You said that this row is not yours, so no list row stands behind this cable."
REFUSED_CAVEAT = "The cable is only the first step."


def not_found(pair, meta, pages=None, brand_on=None):
    """(words, side): the box that was not found. A list belongs to the maker its id starts with (pylontech-2.38).
    Two lists are "these lists"; a list that prints the inverter's brand gets "not your model"."""
    n = len(list(pages or meta or {}))
    where = "on this list" if n <= 1 else "on these lists"
    makers = {lid.split("-")[0] for lid in list(meta or {}) + list(pages or {})}
    first = {s: pair[s]["brand"].strip().split()[0].lower() if pair[s]["brand"].strip() else "" for s in pair
             if s in ("inverter", "battery")}
    if not makers:
        return (f"We hold no maker's list for {pair['inverter']['brand'].strip()} or for "
                f"{pair['battery']['brand'].strip()}."), "pair"
    if first["inverter"] in makers and first["battery"] not in makers:
        return f"We did not find your battery {where}.", "battery"
    if brand_on:
        on = "this list" if n <= 1 else ("one of these lists" if len(brand_on) == 1 else "these lists")
        return f"We found {pair['inverter']['brand'].strip()} on {on}, but not your model.", "inverter"
    return f"We did not find your inverter {where}.", "inverter"


def both_held(pair):
    """The cable step can read both boxes only when we hold a manual for each; else no "See what the two manuals say"."""
    from engine.cable import manuals_for
    return all(manuals_for(pair).values())


def no_manual(pair):
    """The boxes we hold no manual for, as typed: the page says why it offers no "See what the two manuals say"."""
    from engine.cable import manuals_for
    got = manuals_for(pair)
    return [f"{pair[s]['brand'].strip()} {pair[s]['model'].strip()}" for s, k in (("inverter", "a"), ("battery", "b"))
            if not got[k]]
# what the page gets of an offered row; inner scores stay on the server
ROW_FIELDS = ("ref", "doc", "page", "row", "cell", "printed", "label", "typed", "kind", "why", "printed_marks", "typed_marks",
              "can_confirm", "picture", "picture_phone", "head_in_picture", "columns", "item", "list_name")


class Server:
    def __init__(self, ledger_path, saved_runs, live_fn, clock, public_daily_cap=PUBLIC_DAILY_CAP_DOLLARS,
                 hard_stop=HARD_STOP_DOLLARS, judge_share=JUDGE_SHARE_DOLLARS, public_share=PUBLIC_SHARE_DOLLARS,
                 estimate=ESTIMATE_PER_ANSWER, per_visitor_per_hour=PER_VISITOR_PER_HOUR,
                 max_live_at_once=MAX_LIVE_AT_ONCE, judge_wait_seconds=JUDGE_WAIT_SECONDS, prior_spend=0.0,
                 judge_code=_UNSET, public_first_day=PUBLIC_FIRST_DAY, public_last_day=PUBLIC_LAST_DAY,
                 credit_last_day=CREDIT_LAST_DAY, find_rows=None, confirm_fn=None, live_off=False):
        """live_fn(pair) -> (answer, real dollars). saved_runs: {pair id: an answer from a real earlier run}.
        judge_code: only tests pass it; the server reads the environment variable.
        find_rows(pair) -> {"found_by", "rows", "lists", "pages"}: the free step "Is this your inverter?"
        (engine.confirm.find_rows). confirm_fn(pair, row) -> (answer, real dollars): the paid part for the row the
        person confirmed (engine.confirm.answer_confirmed), or None for the cable question when no list names the pair
        (engine.confirm.answer_no_list). Without them the old one-step answer runs."""
        self.find_rows = find_rows
        self.confirm_fn = confirm_fn
        self.live_off = live_off  # no model key on this server: the paid step is never tried (why "no_key")
        self.ledger = SpendLedger(ledger_path, prior_spend, judge_share, public_share, hard_stop)
        self.saved = saved_runs
        self.live_fn = live_fn
        self.clock = clock
        self.public_daily_cap = public_daily_cap
        self.public_days = (public_first_day, public_last_day)
        self.credit_last_day = credit_last_day
        self.estimate = estimate
        self.per_hour = per_visitor_per_hour
        self.judge_wait = judge_wait_seconds
        self.slots = threading.BoundedSemaphore(max_live_at_once)
        self.public_slots = threading.BoundedSemaphore(max(0, max_live_at_once - SLOTS_KEPT_FOR_JUDGES))
        code = os.environ.get(JUDGE_CODE_ENV) if judge_code is _UNSET else judge_code
        self._code = code.encode("utf-8") if code else None
        if self._code is None:
            log.warning("judge door is closed: %s is not set; every request uses the public door", JUDGE_CODE_ENV)
        self.salt = os.urandom(16)  # visitor ids are hashed with a salt that never leaves memory
        self.seen = {}               # hashed visitor -> times of public live answers in the last hour (memory only)
        self.wrong = {}              # hashed visitor -> (clock hour, wrong codes in it) (memory only)
        self.seen_lock = threading.Lock()

    def public_window(self):
        """For the page: when the public door gives live answers, and whether it does now."""
        first, last = self.public_days
        return {"first_day": first.isoformat() if first else None, "last_day": last.isoformat() if last else None,
                "open_now": public_closed(self.clock(), first, last) is None,
                "daily_cap_dollars": self.public_daily_cap}

    def _who(self, visitor):
        return hashlib.sha256(self.salt + visitor.encode("utf-8")).hexdigest()[:16]

    def _is_judge(self, who, code, t):
        if not code or self._code is None:
            return False
        h = _hour(t)
        with self.seen_lock:
            hour, n = self.wrong.get(who, (h, 0))
            if hour != h:
                hour, n = h, 0
            if n > WRONG_CODES_PER_HOUR:
                return False  # codes from this visitor are ignored for the rest of this hour
            ok = hmac.compare_digest(code.encode("utf-8"), self._code)
            if not ok:
                self.wrong[who] = (hour, n + 1)
            return ok

    def _take_rate(self, who, t):
        with self.seen_lock:
            times = [x for x in self.seen.get(who, []) if t - x < 3_600]
            if len(times) >= self.per_hour:
                self.seen[who] = times
                return False
            times.append(t)
            self.seen[who] = times
            return True

    def _fallback(self, door, pair, why):
        if pair["id"] in self.saved:
            from engine.present import held_answer
            saved = self.saved[pair["id"]]
            return {"door": door, "mode": "saved", "answer": held_answer(saved) if isinstance(saved, dict) else saved, "why": why}
        out = {"door": door, "mode": "paused", "answer": None, "why": why}
        if why == "public_not_open" and self.public_days[0]:
            out["opens"] = self.public_days[0].isoformat()  # paused words: the date comes from the server's setting
        return out

    def _take_slot(self, door):
        """True when a slot is held. A judge waits, then goes over the slot limit rather than wait for ever."""
        if door == "public":
            if not self.public_slots.acquire(blocking=False):
                return None
            if not self.slots.acquire(blocking=False):
                self.public_slots.release()
                return None
            return "public"
        if self.slots.acquire(timeout=self.judge_wait) if self.judge_wait > 0 else self.slots.acquire(blocking=False):
            return "judge"
        log.warning("a judge waited %.0f s for a live slot; going live over the slot limit", self.judge_wait)
        return "over"

    def _free_slot(self, held):
        if held in ("public", "judge"):
            self.slots.release()
        if held == "public":
            self.public_slots.release()

    def _offer(self, door, rows, pages, meta=None, pair=None):
        left = [r for r in rows if r["can_confirm"]]
        if not left:
            return {"door": door, "mode": "confirm", "state": "not_found", "text": NOT_FOUND_TEXT,
                    "cable_question": both_held(pair) if pair else True,
                    "no_manual": no_manual(pair) if pair else [], "pages": pages,
                    "rows": [{k: r.get(k) for k in ROW_FIELDS} for r in rows],  # rows of another model, as such
                    "meta": meta or {}}
        return {"door": door, "mode": "confirm", "state": "confirm_name", "question": CONFIRM_QUESTION,
                "rows": [{k: r.get(k) for k in ROW_FIELDS} for r in rows], "meta": meta or {}}

    def _confirm_step(self, door, pair, confirm):
        """(reply, None) to send at once, or (None, row) when the person said yes to a good row: the paid part."""
        if confirm is None:  # Found in our own test walk: swapped boxes or a typo are asked about before the rows
            from engine.names_check import check
            names = check(pair)
            if names:
                return {"door": door, "mode": "confirm", "state": "check_names", **names}, None
        elif isinstance(confirm, dict) and confirm.get("answer") == "keep_names":  # the person keeps the typed names
            confirm = None
        found = self.find_rows(pair)
        rows, pages, meta = found["rows"], found.get("pages", {}), found.get("meta", {})
        if confirm is None:
            if not rows:
                words, side = not_found(pair, meta, pages, found.get("brand_on"))
                return {"door": door, "mode": "confirm", "state": "not_found", "text": words, "side": side,
                        "cable_question": both_held(pair), "no_manual": no_manual(pair), "pages": pages, "rows": [],
                        "meta": meta}, None
            return self._offer(door, rows, pages, meta, pair), None
        bad = {"door": door, "mode": "confirm", "state": "bad_confirm"}
        if isinstance(confirm, dict) and confirm.get("answer") == "cable":
            # step 5: the cable question with no row, only when no row the person may confirm is left
            refused = [x for x in (confirm.get("refused") or []) if isinstance(x, dict)]
            if any(r["can_confirm"] and r["ref"] not in refused for r in rows):
                return dict(bad, why="a row of a list may still be yours: answer that first"), None
            return None, (NO_ROW_REFUSED if any(r["can_confirm"] and r["ref"] in refused for r in rows) else NO_ROW)
        if not isinstance(confirm, dict) or confirm.get("answer") not in ("yes", "no"):
            return dict(bad, why="send ref and answer yes or no"), None
        row = next((r for r in rows if r["ref"] == confirm.get("ref")), None)
        if row is None:
            return dict(bad, why="this row was not offered for this pair"), None
        if confirm["answer"] == "no":
            refused = [x for x in (confirm.get("refused") or []) if isinstance(x, dict)] + [row["ref"]]
            rest = [r for r in rows if r["ref"] not in refused]
            if not any(r["can_confirm"] for r in rest):
                return {"door": door, "mode": "confirm", "state": "not_found", "text": NO_TO_ROW_TEXT, "side": "inverter",
                        "cable_question": both_held(pair), "no_manual": no_manual(pair),
                        "pages": pages, "rows": [], "meta": meta}, None
            return self._offer(door, rest, pages, meta, pair), None
        if not row["can_confirm"]:
            return dict(bad, why="a number differs: this row is another model and cannot be confirmed"), None
        return None, row

    def answer(self, visitor, pair, code=None, confirm=None, own=None):
        """confirm: None for the first call; then {"ref": an offered row's ref, "answer": "yes" | "no",
        "refused": [refs the person already said no to]}. own: a person's file for a side with no manual, checked by
        engine.own.parse; it takes the same doors, caps and slots as every answer, and
        only the paid part reads it."""
        t = self.clock()
        who = self._who(visitor)
        door = "judge" if self._is_judge(who, code, t) else "public"
        if credit_ended(t, self.credit_last_day):
            return self._fallback(door, pair, "credit_end")  # after the credit ends, any use bills a card
        if door == "public":
            closed = public_closed(t, *self.public_days)
            if closed:
                return self._fallback(door, pair, closed)
        row = None
        if self.find_rows is not None:
            reply, row = self._confirm_step(door, pair, confirm)  # free: code only, no money, no visitor count
            if reply is not None:
                return reply
        if self.live_off:  # no key, no paid step, no money reserved or counted
            return self._fallback(door, pair, "no_key")
        if door == "public" and not self._take_rate(who, t):
            return self._fallback(door, pair, "visitor_limit")
        why, pool = self.ledger.reserve(door, self.estimate, t, self.public_daily_cap)
        if why:
            return self._fallback(door, pair, why)
        if door == "judge" and self.ledger.fault:
            log.error("judge answer served live while the spend ledger is unreadable; held inside the hard stop")
        held = self._take_slot(door)
        if held is None:
            self.ledger.settle(pool, self.estimate, 0.0, t, who)
            return self._fallback(door, pair, "busy")
        try:
            if row is None:
                ans, dollars = self.live_fn(pair)
            else:
                none = row is NO_ROW or row is NO_ROW_REFUSED
                ans, dollars = (self.confirm_fn(pair, None if none else row) if own is None else
                                self.confirm_fn(pair, None if none else row, own=own))
                if row is NO_ROW_REFUSED and isinstance(ans, dict):
                    ans = dict(ans, text=REFUSED_TEXT, caveat=REFUSED_CAVEAT)
        except Exception as e:
            # A clear refusal (HTTP 4xx, or 529 busy) is not billed. Anything else, such as a timeout,
            # may have been processed and billed, so it counts the full estimate.
            msg = str(e)
            refused = "HTTP 4" in msg or "HTTP 529" in msg
            self.ledger.settle(pool, self.estimate, 0.0 if refused else self.estimate, t, who)
            out = self._fallback(door, pair, "live_error")
            out["error"] = msg[:200]
            return out
        finally:
            self._free_slot(held)
        self.ledger.settle(pool, self.estimate, dollars, t, who)
        from engine.present import held_answer  # no pin reaches the page while cables are held
        out = {"door": door, "mode": "live", "answer": held_answer(ans) if isinstance(ans, dict) else ans, "dollars": dollars}
        if row is not None:
            out["state"] = "answer"
        return out
