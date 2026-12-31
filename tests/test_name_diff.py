"""Compare the printed name with the typed name, in code.

A number or a code with a number that differs makes it another model: never a yes. Words that differ, a family,
a range or a brand row: the person is asked. The same name: the person is still asked (one tap)."""
from engine.names import name_diff


def test_the_same_name():
    d = name_diff("SPF 5000 ES", "SPF 5000 ES")
    assert d["kind"] == "same" and d["printed_marks"] == [] and d["typed_marks"] == []


def test_case_and_dashes_do_not_count():
    assert name_diff("SUN-5K-SG04LP1-EU", "sun 5k sg04lp1 eu")["kind"] == "same"


def test_a_code_with_a_number_differs_sg03_is_not_sg04():
    d = name_diff("SUN-3K-SG04LP1-EU", "SUN-3K-SG03LP1-EU")
    assert d["kind"] == "other_model"
    assert "SG04LP1" in d["why"] and "SG03LP1" in d["why"]
    p = "SUN-3K-SG04LP1-EU"
    assert [p[a:b] for a, b in d["printed_marks"]] == ["4"]


def test_g2_is_not_g3():
    assert name_diff("PLENTICORE plus G2", "PLENTICORE plus G3 10")["kind"] == "other_model"


def test_a_power_outside_the_printed_range():
    d = name_diff("ET 5-10", "GW15K-ET")
    assert d["kind"] == "other_model" and "15" in d["why"]
    assert name_diff("ET 5-10", "GW8K-ET")["kind"] == "words"  # inside the range: ask


def test_an_extra_word_on_the_nameplate_is_asked():
    d = name_diff("INGECON SUN STORAGE 6TL M", "INGECON SUN STORAGE 1Play 6TL M")
    assert d["kind"] == "words"
    t = "INGECON SUN STORAGE 1Play 6TL M"
    assert "1Play" in "".join(t[a:b] for a, b in d["typed_marks"])


def test_a_family_row_is_asked_even_with_more_numbers_on_the_nameplate():
    assert name_diff("Multiplus 48V Series", "MultiPlus-II 48/5000")["kind"] == "words"
    assert name_diff("Quattro 48V", "Quattro 48/5000/70-100/100")["kind"] == "words"


def test_a_size_written_another_way_is_asked():
    assert name_diff("SH4.6RS", "SH4K6")["kind"] in ("words", "other_model")  # never "same"
    assert name_diff("SI 8.0H-12", "Sunny Island 8.0H")["kind"] == "words"


def test_a_brand_row_is_asked():
    assert name_diff("All the Low voltage inverter series", "SPF 5000 ES")["kind"] == "words"


def test_two_codes_with_numbers_that_each_name_cannot_both_be_right():
    # work rows A145, A165, A182 (25 Dec 2026): a careless tap gave a yes for another model
    assert name_diff("SH5.0RT", "SH5.0RS")["kind"] == "other_model"
    assert name_diff("SUN-(5-12)K-SG04LP3-EU", "SUN-5K-G03-EU")["kind"] == "other_model"
    assert name_diff("HYS-(6.0)LV-EUG1", "HYS-6.0LV-USG1")["kind"] == "other_model"


def test_a_code_the_list_prints_that_the_nameplate_also_has_is_fine():
    assert name_diff("SPH 3K~10K TL", "SPH 5000TL")["kind"] == "words"


def test_footnote_marks_and_sizes_inside_codes():
    # work rows A199, A211, A213, A219, A232 (25 Dec 2026): right rows the careful person could not confirm
    assert name_diff("SBS6.0-10(1)", "Sunny Boy Storage 6.0-10")["kind"] == "words"
    assert name_diff("SI 6.0-H", "Sunny Island 6.0H-12")["kind"] == "words"
    assert name_diff("HHT series(2)", "HHT-10000")["kind"] == "words"
    assert name_diff("S6-EH3P(5-10)K-H-EU", "S6-EH3P10K-H-EU")["kind"] == "words"
    assert name_diff("S6-EA1P(3.6-6)K-L", "S6-EA1P5K-L")["kind"] == "words"
    assert name_diff("S6-EH3P(5-10)K-H-EU", "S6-EH3P15K-H-EU")["kind"] == "other_model"  # 15 is outside 5 to 10


# The sealed name rows: two misses of the careless person. These two rows are now
# used, so a pass on them proves nothing about new rows.

def test_both_names_print_a_sales_region_and_they_differ_is_another_model():
    """N057: SUN-(5-8)K-SG01LP1-US against SUN-5K-SG01LP1-EU."""
    d = name_diff("SUN-(5-8)K-SG01LP1-US", "SUN-5K-SG01LP1-EU")
    assert d["kind"] == "other_model" and "US" in d["why"] and "EU" in d["why"]
    assert name_diff("SUN-6K-SG04LP1-AU", "SUN-6K-SG04LP1-EU")["kind"] == "other_model"


def test_a_sales_region_that_only_one_side_prints_stays_words():
    assert name_diff("SUN-5K-SG04LP1", "SUN-5K-SG04LP1-EU")["kind"] == "words"
    assert name_diff("SUN-5K-SG04LP1-EU", "SUN-5K-SG04LP1")["kind"] == "words"


def test_the_list_prints_a_number_code_the_nameplate_does_not_have_is_another_model():
    """N060: SUN-(7-10)K-SG05LP1-EU-SM2 against SUN-10K-SG05LP1-EU."""
    d = name_diff("SUN-(7-10)K-SG05LP1-EU-SM2", "SUN-10K-SG05LP1-EU")
    assert d["kind"] == "other_model" and "SM2" in d["why"]


def test_only_the_nameplate_has_the_extra_number_code_stays_words():
    assert name_diff("SUN-10K-SG05LP1-EU", "SUN-10K-SG05LP1-EU-SM2")["kind"] == "words"
