"""Part E: find the row, compare the names, the person confirms, then the code
reads the battery's own cell and the notes of THAT row. The code alone never offers a row whose number differs."""
import pytest

from engine import docs, rows

PYL, LVS, HVB = "pylontech-2.38", "byd-lvs-1.11", "byd-hvb-1.6"


def need(*ids):
    for i in ids:
        if not (docs.RAW / docs.FILES[i]).exists():
            pytest.skip(f"the maker's paper {i} is not in data/raw; fetch it with: python tools/fetch_papers.py")


def pair(ib, im, bb, bm):
    return {"id": "T", "inverter": {"brand": ib, "model": im}, "battery": {"brand": bb, "model": bm}}


def test_the_code_finds_the_row_and_the_names_are_the_same():
    need(PYL)
    c = rows.candidates(pair("Growatt", "SPF 5000 ES", "Pylontech", "US5000"), [PYL])
    top = c["rows"][0]
    assert c["found_by"] == "code" and top["page"] == 6
    assert top["printed"] == "SPF 5000 ES" and top["label"] == "prints"
    assert top["kind"] == "same" and top["can_confirm"]


def test_an_opened_slash_name_is_what_the_list_means_not_what_it_prints():
    need(LVS)
    c = rows.candidates(pair("Deye", "SUN-5K-SG04LP1-EU", "BYD", "Battery-Box Premium LVS 8.0"), [LVS])
    r = next(x for x in c["rows"] if "SUN-3/3.6/5/6K-SG04LP1-EU" in x["row"])
    assert r["printed"] == "SUN-5K-SG04LP1-EU" and r["label"] == "means"


def test_sg03_gets_only_rows_it_cannot_confirm():
    need(LVS)
    c = rows.candidates(pair("Deye", "SUN-3K-SG03LP1-EU", "BYD", "Battery-Box Premium LVS 8.0"), [LVS])
    assert c["found_by"] == "near" and c["rows"]
    assert not [x for x in c["rows"] if x["can_confirm"]]
    assert all(x["kind"] == "other_model" for x in c["rows"])


def test_at_most_three_rows_are_offered():
    need(LVS)
    c = rows.candidates(pair("Deye", "SUN-3K-SG03LP1-EU", "BYD", "Battery-Box Premium LVS 8.0"), [LVS])
    assert len(c["rows"]) <= 3


def test_a_confirmed_row_gives_the_code_answer_yes():
    need(PYL)
    p = pair("Growatt", "SPF 5000 ES", "Pylontech", "US5000")
    top = rows.candidates(p, [PYL])["rows"][0]
    out = rows.judge(p, [PYL], top["ref"])
    assert out["kind"] == "yes" and out["page"] == 6


def test_a_confirmed_row_gives_the_code_answer_no_from_its_own_cell():
    need(HVB)
    p = pair("Fronius", "Symo GEN24 10.0 Plus", "BYD", "Battery-Box Premium HVB")
    c = rows.candidates(p, [HVB])
    assert c["rows"]
    out = rows.judge(p, [HVB], c["rows"][0]["ref"])
    assert out["kind"] == "no" and out["cell"] == "/"


def test_a_row_of_another_list_is_refused():
    need(PYL)
    p = pair("Growatt", "SPF 5000 ES", "Pylontech", "US5000")
    ref = dict(rows.candidates(p, [PYL])["rows"][0]["ref"], doc=LVS)
    with pytest.raises(ValueError):
        rows.judge(p, [PYL], ref)


def test_a_row_that_cannot_be_confirmed_is_never_judged():
    need(LVS)
    p = pair("Deye", "SUN-3K-SG03LP1-EU", "BYD", "Battery-Box Premium LVS 8.0")
    r = rows.candidates(p, [LVS])["rows"][0]
    with pytest.raises(ValueError):
        rows.judge(p, [LVS], r["ref"])


def test_each_row_names_its_picture_cut_on_this_pc():
    need(PYL)
    top = rows.candidates(pair("Growatt", "SPF 5000 ES", "Pylontech", "US5000"), [PYL])["rows"][0]
    assert top["picture"].startswith(f"rows/{PYL}/p6-") and top["picture"].endswith(".png")
    assert top["columns"]  # the names of the columns, as our own text above the row


def test_no_row_means_no_model_call_and_the_list_says_so():
    """E3 dropped: no row found by the code gives "none", never a model's proposal."""
    import inspect
    assert list(inspect.signature(rows.candidates).parameters) == ["pair", "list_ids"]
    need(PYL)
    c = rows.candidates(pair("Easun", "ISolar SMG II 5.5KW", "Pylontech", "US5000"), [PYL])
    assert c == {"found_by": "none", "rows": []}
