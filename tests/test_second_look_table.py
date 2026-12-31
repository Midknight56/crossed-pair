"""Found in our own test walk: the README's table "When the model is asked a second time" says what engine/witness.py find_page
does. Each row is run here with stand-ins for the page words, so the table cannot drift from the code."""
import re
from pathlib import Path

import pytest

from engine import docs, witness

ROOT = Path(__file__).resolve().parents[1]
H, L = 4, 5  # the model's first reading
OTHER = (1, 2)


def _found(words):
    f = witness._empty()
    for w in words:
        if w[0] == "pins":
            f["CANH"].add(w[1]); f["CANL"].add(w[2])
        if w[0] == "split":  # both labels printed, but not as a pair in one table
            f["CANH"].add(H); f["CANL"].add(L); f["pairs"] = set()
    return f


@pytest.fixture
def page(monkeypatch):
    s = {"text": {}, "ocr": {}, "again": [], "ai": None, "cells": None, "text_paper": False, "asked": []}
    monkeypatch.setattr(witness, "page_words", lambda d, p: s["text"].get(p, [("word",)] * 40))
    monkeypatch.setattr(docs, "ocr_words", lambda d, p: s["ocr"].get(p, []))
    monkeypatch.setattr(docs, "ocr_again", lambda d, p: s["again"])
    monkeypatch.setattr(docs, "is_text", lambda d: s["text_paper"])
    monkeypatch.setattr(witness, "text_read", lambda words, port=None: (_found(words), True))
    monkeypatch.setattr(witness, "pin_column_digits", lambda words: words)

    def second_ai(client, doc, pg, port, side=None):
        s["asked"].append("second")
        return s["ai"], ["c"]

    def look_cells(client, png):
        s["asked"].append("cells")
        return [], "c"
    monkeypatch.setattr(witness, "second_ai", second_ai)
    monkeypatch.setattr(witness, "pictures", lambda d, p: [] if s["text_paper"] else ["png"])
    monkeypatch.setattr(witness, "look_cells", look_cells)
    monkeypatch.setattr(witness, "join_cells", lambda rows: {"CANH": {s["cells"][0]}, "CANL": {s["cells"][1]}}
                        if s["cells"] else {"CANH": set(), "CANL": set()})
    monkeypatch.setattr(witness, "_table_pairs", lambda t: {(s["cells"][0], s["cells"][1])} if s["cells"] else set())

    def run():
        v, pg, how, _, _ = witness.find_page(object(), "d", 1, [1, 2], H, L, {}, port_name="BMS", side="b")
        return v, how, s["asked"]
    s["run"] = run
    return s


def test_a_the_text_layer_finds_other_pins(page):
    page["text"][1] = [("pins", *OTHER)]
    assert page["run"]() == ("differ", "text", [])


def test_b_text_or_scanner_finds_the_same_pins_on_a_page_we_sent(page):
    page["text"][2] = [("pins", H, L)]
    assert page["run"]() == ("same", "text", [])
    page["text"][2] = []
    page["ocr"][2] = [("pins", H, L)]
    assert page["run"]() == ("same", "ocr", [])


def test_c_the_scanner_differs_and_its_second_reading_agrees(page):
    page["ocr"][1] = [("pins", *OTHER)]
    page["again"] = [("pins", H, L)]
    assert page["run"]() == ("same", "ocr_again", [])


def test_d_the_scanner_differs_and_its_second_reading_does_not_agree(page):
    page["ocr"][1] = [("pins", *OTHER)]
    page["ai"] = (H, L)
    assert page["run"]() == ("same", "second_ai", ["second"])  # two model readings against the scanner: a wire
    page["asked"].clear()
    page["ai"] = OTHER
    assert page["run"]()[:2] == ("differ", "ocr")


def test_e_no_page_confirms_and_nothing_differs_also_on_a_page_with_a_text_layer(page):
    assert len(witness.page_words("d", 1)) >= witness.TEXT_LAYER_WORDS  # the stand-in page has a text layer
    page["ai"] = (H, L)
    assert page["run"]() == ("same", "second_ai", ["second"])
    page["asked"].clear()
    page["ai"] = OTHER
    assert page["run"]() == ("differ", "second_ai", ["second"])


def test_f_no_answer_and_the_words_print_both_labels_but_not_as_our_pair(page):
    page["text"][1] = [("split",)]
    assert page["run"]() == ("none", "text", ["second"])


def test_g_no_answer_and_no_words_the_model_copies_the_cells(page):
    page["cells"] = (H, L)
    assert page["run"]() == ("same", "picture", ["second", "cells"])


def test_a_web_page_is_never_asked_a_second_time(page):
    page["text_paper"] = True
    assert page["run"]() == ("none", "none", [])


def test_the_readme_table_says_the_same():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    part = text.split("### When the model is asked a second time", 1)[1].split("\n## ", 1)[0]
    rows = [r for r in part.splitlines() if re.match(r"\| [A-G] \|", r)]
    assert [r[2] for r in rows] == list("ABCDEFG")
    asked = {r[2]: r.rsplit("|", 2)[1].strip() for r in rows}
    assert asked == {"A": "no", "B": "no", "C": "no", "D": "yes", "E": "yes", "F": "yes, no answer",
                     "G": "yes, twice"}
    # SECOND_AI_PICTURES: on (True), row E covers every page of a PDF, also one with a text layer
    assert ("also on a page with a text layer" in rows[4]) == bool(witness.SECOND_AI_PICTURES)
    assert "web page" in part and "never asked a second time" in part
