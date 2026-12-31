"""Every part of a quote that holds a digit must be on the page as printed, spaces ignored.

The first live test marked 3 quotes as checked although a model name in them is not printed on the page.
The words of a table row may come out of the PDF in another order, so parts are tested one by one,
never side by side.
"""
import pytest

from engine import docs
from engine.schema import quote_on_page


def page(doc, n):
    if not docs.doc_path(doc).exists():
        pytest.skip(f"{doc} not on this machine")
    return docs.page_texts(doc)[n]


@pytest.mark.parametrize("quote", [
    "Single Phase LV Hybrid Inverter: SUN-(3-6)K-SG05LP1-EU; SUN-(3-6)K-SG05LP1-EU-SM2;",  # P00, live row
    "SUN-(3-6)K-SG05LP1-EU; SUN-(3-6)K-SG05LP1-EU-SM2; SUN-(3-10)K-SG05LP1-EU-AM2;",       # P02, live row
])
def test_a_misread_range_on_deye_0133_page_1_is_not_checked(quote):
    assert not quote_on_page(quote, page("deye-0133", 1))


def test_a_misprinted_model_name_on_deye_0133_page_3_is_not_checked():  # P01, live row
    q = ("PYLON US2000B/US3000/US2000C/US3000C/UP5000/US5000/Force L1/Force L2/US2000D/US3000D/US5000/"
         "Pelio L_5_12/FB-L-5.12/FB-L-5.12-EU/FB-L-16 CAN 00")
    assert not quote_on_page(q, page("deye-0133", 3))


@pytest.mark.parametrize("doc,n,quote", [
    ("deye-0133", 1, "SUN-(3.6-8)K-SG05LP1-EU"),                                   # as printed
    ("deye-0133", 2, "BYD Battery-Box LV Flex Lite/ LV5.0/LV5.0+/LV5.0+(2026)"),   # P02, live row
    ("deye-0002", 1, "Victron All the Low voltage inverter series CAN 0"),         # P03, live row
    ("deye-0133", 3, "PYLON US3000C Pelio_L_5.12"),                                # words from one row
])
def test_a_quote_as_printed_is_still_checked(doc, n, quote):
    assert quote_on_page(quote, page(doc, n))


def test_parts_are_not_asked_to_stand_side_by_side():
    text = "MUST | PV1800 VHM\n3KW - 5.5KW\nUS2000 US3000C"
    assert quote_on_page("MUST PV1800 VHM US3000C 3KW - 5.5KW", text)
