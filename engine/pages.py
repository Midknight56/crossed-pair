"""Finds the communication pages in a long manual, before any model sees it.

A manual has 20 to 60 pages. Only a few hold the port, the protocol, the pin table and the battery menu.
This finder scores each page's text by the words such pages use, in English and French, and pushes
contents pages down. Pin tables are often pictures; their headings are usually still text, so the page
is still found. The model then reads only the top pages as pictures, which keeps each answer cheap.
"""
import re

# (pattern, weight). Each pattern counts once per page, plus a small bonus for repeats.
SIGNS = [
    (r"\bcan[ ._-]?h\b|\bcanh\b|\bcan\.h\b", 4),
    (r"\bcan[ ._-]?l\b|\bcanl\b|\bcah-l\b|\bcan\.l\b", 4),
    (r"\b(rs)?-?485[ ._-]?[ab]\b|\b485_[ab]\b", 4),
    (r"\bpin ?\d\b|\bpin\b|\bbroches?\b", 3),
    (r"rj-?45", 3),
    (r"port pin|port definition|définition|terminal definition|affectation des broches", 5),
    (r"\bbms\b", 2),
    (r"\bpcs\b", 2),
    (r"rs-?485|\bcan\b", 2),
    (r"lithium mode|li-?bms|batt(ery)? mode|battery type|type de batterie|\blib\b|lithium battery communication|communication avec batterie", 4),
    (r"protocol|protocole", 2),
    (r"baud|kbps|bps\b", 3),
    (r"\bdip ?\d?\b|dip switch|terminal resistance|add switch", 4),
    (r"communication", 1),
]

CONTENTS = re.compile(r"(\.\s?){8,}|contents|table des matières|sommaire", re.I)


def score_page(text):
    t = (text or "").lower()
    if not t.strip():
        return 0.0
    score = 0.0
    for pat, w in SIGNS:
        hits = len(re.findall(pat, t))
        if hits:
            score += w + min(hits - 1, 4) * 0.5
    if CONTENTS.search(t) and len(re.findall(r"\.{5,}", t)) >= 3:
        score *= 0.2
    return score


def rank_pages(page_texts, top=5):
    """[(page, score)] best first, only pages that score above zero."""
    scored = [(p, score_page(t)) for p, t in page_texts.items()]
    scored = [x for x in scored if x[1] > 0]
    scored.sort(key=lambda x: (-x[1], x[0]))
    return scored[:top]
