"""Misread ranges: P02 was a wrong "no" because the model read the printed
"SUN-(3.6-8)K-SG05LP1-EU" as "SUN-(3-6)K". Where a page has a text layer, its text goes with the picture,
so the model can read the exact characters. A page with no text layer (a picture only) still goes as a picture."""
import pytest

from engine import ask, docs


def need(d):
    if not docs.doc_path(d).exists():
        pytest.skip(f"{d} not on this machine")


def texts(unit):
    return [x["text"] for x in unit["parts"] if x["type"] == "text"]


def test_a_list_page_with_a_text_layer_sends_its_text_beside_the_picture():
    need("deye-0133")
    u = ask._page_unit("deye-0133", 1, docs.page_texts("deye-0133"))
    assert u["images"] >= 1
    assert any("SUN-(3.6-8)K-SG05LP1-EU" in t for t in texts(u))


def test_a_page_with_no_text_layer_sends_only_its_picture():
    need("deye-se-g10.2")
    u = ask._page_unit("deye-se-g10.2", 21, {21: "   "})
    assert u["images"] >= 1
    assert not any("text layer" in t for t in texts(u))


def test_the_prompt_example_is_not_a_real_deye_range():
    # the old example "SUN-(3-6)K-SG04LP1-EU" is the exact misreading the model made twice
    assert "SUN-" not in ask.LIST_RULES
    assert "text layer" in ask.LIST_RULES
