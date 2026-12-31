"""Found in the fourth outside check: "Growatt SPF 3500 ES manual" stood under a pin table for a typed SPF 5000 ES. That
manual covers both models, and its cover prints both. Every manual's title now names each model it covers, so the
typed model is in it."""
from engine.cable import COVERS
from engine.names import compact
from engine.present import doc_title

# a title that names its models another way, with the reason
OTHER_WAY = {
    "victron-ve-can-bms-cable": "the manual of the cable, for every GX device; the inverter is not its subject",
    "deye-sun-3-6k-sg04lp1-eu-2024": "the cover's own short form SUN-3/3.6/5/6K-SG04LP1-EU names all four",
    "solis-s6-eh2p-lv": "a range: S6-EH2P 9.6 to 16kW LV is the S6-EH2P LV family",
    "luxpower-sna-3-6k": "a range: SNA 3000 to 6000 holds SNA 5000 and SNA 6000",
}


def named(model, title):
    """The whole model, or a shared stem and the model's own last word ("Sunny Island 4.4M, 6.0H and 8.0H")."""
    w = model.replace("-", " ").split()
    return compact(model) in compact(title) or (compact(w[0]) in compact(title) and w[-1].lower() in
                                                 title.replace("-", " ").lower().translate(str.maketrans(",()", "   ")).split())


def test_every_title_names_every_model_it_covers():
    bad = []
    for doc, (_, _, models) in COVERS.items():
        if doc in OTHER_WAY or doc.startswith("sealed-"):
            continue
        t = compact(doc_title(doc))
        bad += [(doc, doc_title(doc), m) for m in models if not named(m, doc_title(doc))]
    assert not bad, bad


def test_the_growatt_title_is_as_its_cover():
    assert doc_title("growatt-spf-3500-5000-es") == "Growatt SPF 3500 ES and SPF 5000 ES manual"
