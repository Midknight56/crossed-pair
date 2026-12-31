"""Found in our own test walk: the ring on a manual's pin table marks the cell of the pin in the column of the port the answer
names, never the same words in another port's column. Where the page prints other letters than our name, the cell of
that pin is ringed and a line under the picture says what the page prints."""
import pytest

from engine import docs, present

PYLON = "pylontech-us3000c-ul"
needs_paper = pytest.mark.skipif(not docs.doc_path(PYLON).is_file(), reason="the maker's manual is not in this copy")


@needs_paper
def test_the_ring_stays_in_the_port_column_of_the_answer():
    cells = present.cell_boxes(PYLON, 19, "A/CAN", {4: "CAN-H", 5: "CAN-L"})
    b_column_x0 = 141  # "B/RS485" starts here (points, read from the page's words)
    assert set(cells) == {4, 5}
    for pin, c in cells.items():
        assert c["box"][2] < b_column_x0, pin  # the whole ring is left of the B/RS485 column
    assert cells[5]["printed"] == "CAH-L"
    assert cells[4]["printed"] == "CAN-H"


@needs_paper
def test_a_cell_that_prints_other_letters_gets_one_line():
    lines = present.printed_notes(PYLON, 19, "A/CAN", {4: "CAN-H", 5: "CAN-L"})
    assert lines == ['The page prints "CAH-L" for pin 5.']


@needs_paper
def test_no_cell_no_ring():
    assert present.cell_boxes(PYLON, 19, "A/CAN", {12: "CAN-H"}) == {}
    assert present.cell_boxes(PYLON, 19, "Port X", {4: "CAN-H"}) is None  # no such column: the old rings stand


@needs_paper
def test_the_paper_of_an_answer_carries_the_line():
    port = {"name": "A/CAN", "doc": PYLON, "page": 19,
            "pins": {"1": "These pins shall be NULL", "4": "CAN-H", "5": "CAN-L", "6": "CAN-GND"}}
    paper = present._paper(port, "b", {4, 5})
    assert paper["printed_notes"] == ['The page prints "CAH-L" for pin 5.']
    assert paper["picture"]
