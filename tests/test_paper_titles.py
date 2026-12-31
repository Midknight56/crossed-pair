"""No paper the app can name shows its file id to people. Every paper of
engine/docs.py, and the two practice manuals the saved answers show, has a human title (maker, model, "manual" or
"list") taken from the paper's own cover."""
import pytest

from engine import docs, present

PRACTICE = {"luxpower-lxp-3-6k": "manuals/cable-test/luxpower_lxp_3-6k_hybrid_manual.pdf",
            "byd-hvs-hvm": "manuals/cable-test/byd_hvs_hvm_operating_manual.pdf"}


@pytest.mark.parametrize("doc", sorted(set(docs.FILES) | set(PRACTICE)))
def test_every_paper_has_a_human_title(doc):
    title = present.doc_title(doc)
    assert title and title != doc, doc
    assert {"manual", "list"} & set(title.replace(",", " ").split()), title


def test_list_titles_read_as_people_say_them():
    assert present.doc_title("deye-0133") == "Deye approved battery list"
    assert present.doc_title("victron-wiki") == "Victron Energy battery compatibility list"
    assert present.doc_title("luxpower-lxp-3-6k") == "Luxpower LXP 3K to 6K Hybrid manual"
