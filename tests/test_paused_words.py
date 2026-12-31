"""Paused words: when there is no live answer the page says why in
plain words and offers the two saved examples as buttons. The date comes from the server's setting. An example always
says that it is a saved answer, never the answer for the pair the person typed."""
import datetime as dt
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from engine import serve
from engine.serve import Server
from host import flow

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
PAIR = {"id": "web"}


def utc5(y, m, d, hh=12):
    return dt.datetime(y, m, d, hh, tzinfo=serve.DAY_ZONE).timestamp()


def server(tmp_path, t, **kw):
    return Server(tmp_path / "s.jsonl", {}, lambda pair: ({"verdict": "x"}, 0.05), lambda: t, judge_code="c", **kw)


def test_before_the_start_day_the_reply_carries_the_servers_date(tmp_path):
    s = server(tmp_path, utc5(2027, 1, 5), **flow.door_days({"PUBLIC_FIRST_DAY": "2027-02-01"}.get))
    out = s.answer("v", PAIR)
    assert (out["mode"], out["why"], out["opens"]) == ("paused", "public_not_open", "2027-02-01")
    out = server(tmp_path, utc5(2027, 1, 5)).answer("v", PAIR)
    assert out["opens"] == "2027-03-11"


def test_the_day_cap_has_its_own_reason(tmp_path):
    s = server(tmp_path, utc5(2027, 3, 12), public_daily_cap=0.07, estimate=0.05)
    assert s.answer("v", PAIR)["mode"] == "live"
    assert s.answer("v", PAIR)["why"] == "day_cap"


def test_a_spent_share_is_not_the_day_cap(tmp_path):
    s = server(tmp_path, utc5(2027, 3, 12), public_share=0.10, estimate=0.05)
    s.ledger.add(0.08, utc5(2027, 3, 11), "earlier", door="public")
    assert s.answer("v", PAIR)["why"] == "spend_cap"


WORDS = {
    json.dumps({"mode": "paused", "why": "public_not_open", "opens": "2027-03-11"}):
        "Live answers open on 11 March 2027. Until then, look at a saved example.",
    json.dumps({"mode": "paused", "why": "public_not_open", "opens": "2027-02-01"}):
        "Live answers open on 1 February 2027. Until then, look at a saved example.",
    json.dumps({"mode": "paused", "why": "day_cap"}):
        "Today's free live answers are used up. New ones come tomorrow. Until then, look at a saved example.",
    # Found in our own test walk: each reason has its own true sentence
    json.dumps({"mode": "paused", "why": "public_not_open"}):
        "Live answers for everyone are not open yet. Until then, look at a saved example.",
    json.dumps({"mode": "paused", "why": "public_closed"}):
        "The days of live answers for everyone have ended. Look at a saved example.",
    json.dumps({"mode": "paused", "why": "spend_cap"}):
        "The money set aside for live answers for everyone is used up. Look at a saved example.",
    json.dumps({"mode": "paused", "why": "judge_share_spent"}):
        "The money set aside for the judges' live answers is used up. Look at a saved example.",
    json.dumps({"mode": "paused", "why": "hard_stop"}):
        "Live answers stopped: the free credit for this app is used up. Look at a saved example.",
    json.dumps({"mode": "paused", "why": "visitor_limit"}):
        "You had 5 live answers in the last hour, the most for one visitor. Try again later, or look at a saved example.",
    json.dumps({"mode": "paused", "why": "credit_end"}):
        "The free credit for live answers has ended. Look at a saved example.",
    json.dumps({"mode": "paused", "why": "no_key"}):
        "This copy has no key for the model, so it gives no live answers. Look at a saved example.",
    json.dumps({"mode": "paused", "why": "busy"}):
        "Another live answer is running now. Try again in a minute, or look at a saved example.",
    json.dumps({"mode": "paused", "why": "live_error"}):
        "The model did not answer. Try again, or look at a saved example.",
    json.dumps({"mode": "paused", "why": "ledger_fault"}):
        "The count of money spent cannot be read now, so live answers wait. Look at a saved example.",
    json.dumps({"why": "no_answer"}): "Live answers are off now. Look at a saved example.",
}


def test_the_visitor_limit_sentence_says_the_servers_number():
    assert serve.PER_VISITOR_PER_HOUR == 5


@pytest.mark.skipif(NODE is None, reason="Node is not installed here")
def test_the_page_words():
    script = ("const {pausedWords} = require(process.argv[1]); const cases = JSON.parse(process.argv[2]);"
              "console.log(JSON.stringify(Object.keys(cases).map(k => pausedWords(JSON.parse(k)))));")
    got = json.loads(subprocess.run([NODE, "-e", script, str(ROOT / "app" / "paused.js"), json.dumps(WORDS)],
                                    capture_output=True, text=True, check=True).stdout)
    assert got == list(WORDS.values())


def test_the_page_offers_the_examples_and_marks_them_saved():
    js = (ROOT / "app" / "app.js").read_text(encoding="utf-8")
    html = (ROOT / "app" / "index.html").read_text(encoding="utf-8")
    assert '<script src="paused.js"></script>' in html
    assert "Live answers are paused now" not in js and "The server did not answer. Please try again." not in js
    assert "pausedBox(" in js and "saved-note" in js
