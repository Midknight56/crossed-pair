"""The page finder on the real manuals. These need the copies in data/raw/ (not in git); they skip without them."""
import pytest

from engine import docs
from engine.pages import rank_pages


def need(doc_id):
    try:
        path = docs.doc_path(doc_id)
    except KeyError:
        pytest.fail(f"unknown doc {doc_id}")
    if not path.exists():
        pytest.skip(f"{path} not on this machine")


@pytest.mark.parametrize("doc_id,must,top", [
    ("deye-se-g10.2", [21, 7], 5),          # pin table is a picture; the heading is text
    ("felicity-ivem-lv", [16], 5),          # two printed pages per PDF page
    ("deye-sun-3-6k-sg04lp1-eu-2024", [53, 37], 6),
    ("pylontech-us3000c-ul", [19, 17], 5),
    ("deye-se-g5.1-pro-b", [10, 9], 5),
    ("felicity-ivem6048-ii-fr", [19], 5),   # French
])
def test_finder_finds_the_communication_pages(doc_id, must, top):
    need(doc_id)
    ranked = rank_pages(docs.page_texts(doc_id), top=top)
    assert [p for p, _ in ranked] and all(m in [p for p, _ in ranked] for m in must), ranked


def test_finder_on_an_empty_manual():
    assert rank_pages({}, top=5) == []


def test_finder_scores_pin_tables_above_a_contents_page():
    texts = {
        1: "Contents ... Lithium Battery Communication ...... 29 BMS information Page .... 27",
        2: "Definition of RJ45 Port Pin for BMS No. RS485/CAN Pin 1 485_B 2 485_A 4 CAN-H 5 CAN-L",
        3: "Grid connection L N PE breaker",
    }
    assert rank_pages(texts, top=1)[0][0] == 2
