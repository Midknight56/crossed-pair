"""Big requests are split. Token Factory writes no size limit for one request (docs read 20 Dec 2026),
so the engine keeps its own cap, cuts tall pages into tiles, and splits again on HTTP 413."""
import json

import pytest

from engine import docs
from engine.ask import (MAX_B64_BYTES_PER_CALL, MAX_IMAGES_PER_CALL, check_list, merge_verdicts, pack_batches)
from engine.client import FakeClient, RequestTooLarge

PAIR = {"id": "P01", "inverter": {"brand": "Deye", "model": "SUN-5K-SG04LP1-EU"},
        "battery": {"brand": "Pylontech", "model": "US3000C"}}


def need(*doc_ids):
    for d in doc_ids:
        if not docs.doc_path(d).exists():
            pytest.skip(f"{d} not on this machine")


def images(content):
    return [p for p in content if p.get("type") == "image_url"]


def b64_bytes(content):
    return sum(len(p["image_url"]["url"]) for p in images(content))


# tiles

def test_a_tall_page_is_cut_into_tiles_that_are_not_tall():
    need("dyness-2026-07-15")
    tiles = docs.page_pngs("dyness-2026-07-15", 1, 110)
    assert len(tiles) >= 3
    import struct
    for t in tiles:
        w, h = struct.unpack(">II", t[16:24])  # PNG header width, height
        assert h / w <= 1.6


def test_a_normal_page_is_one_tile():
    need("deye-0133")
    assert len(docs.page_pngs("deye-0133", 3, 110)) == 1


# packing

def unit(name, n_img, size):
    return {"key": name, "images": n_img, "bytes": size}


def test_pack_keeps_every_batch_under_both_caps_and_keeps_order():
    units = [unit(f"u{i}", 1, 900_000) for i in range(12)]
    batches = pack_batches(units, max_images=10, max_bytes=4_000_000)
    assert [u["key"] for b in batches for u in b] == [f"u{i}" for i in range(12)]
    for b in batches:
        assert sum(u["images"] for u in b) <= 10
        assert sum(u["bytes"] for u in b) <= 4_000_000


def test_pack_puts_everything_in_one_batch_when_it_fits():
    units = [unit(f"u{i}", 1, 100_000) for i in range(5)]
    assert len(pack_batches(units, max_images=10, max_bytes=4_000_000)) == 1


def test_pack_gives_an_oversize_unit_its_own_batch():
    units = [unit("a", 1, 100), unit("big", 3, 9_000_000), unit("b", 1, 100)]
    batches = pack_batches(units, max_images=10, max_bytes=4_000_000)
    assert [[u["key"] for u in b] for b in batches] == [["a"], ["big"], ["b"]]


# merging the answers of the parts

def v(verdict):
    return {"verdict": verdict, "evidence": [], "downgraded": []}


def test_excluded_beats_on_list():
    assert merge_verdicts([v("on_list"), v("excluded")])["verdict"] == "excluded"


def test_on_list_beats_not_on_list():
    assert merge_verdicts([v("not_on_list"), v("on_list")])["verdict"] == "on_list"


def test_not_on_list_needs_every_part_to_say_so():
    assert merge_verdicts([v("not_on_list"), v("not_on_list")])["verdict"] == "not_on_list"
    assert merge_verdicts([v("not_on_list"), v("papers_silent")])["verdict"] == "papers_silent"


# the whole question

SILENT_NO = json.dumps({"verdict": "not_on_list", "evidence": [], "reason": "no row"})


def test_three_lists_go_in_several_calls_each_under_the_cap():
    need("deye-0133", "deye-0002", "pylontech-2.38")
    c = FakeClient([SILENT_NO] * 10)
    out = check_list(c, PAIR, ["deye-0133", "deye-0002", "pylontech-2.38"])
    assert len(c.calls) >= 2
    for _, messages in c.calls:
        content = messages[-1]["content"]
        assert len(images(content)) <= MAX_IMAGES_PER_CALL
        assert b64_bytes(content) <= MAX_B64_BYTES_PER_CALL
    assert out["verdict"] == "not_on_list"
    assert len(out["calls"]) == len(c.calls)


def test_a_413_splits_the_batch_and_still_answers():
    need("deye-0133")
    # 3 pages go (1, 3 and the notes page 10): the one call gets a 413 and splits in two halves
    c = FakeClient([RequestTooLarge("HTTP 413"), SILENT_NO, SILENT_NO])
    out = check_list(c, PAIR, ["deye-0133"], thinking="on")
    assert len(c.calls) == 3
    assert sum(len(images(c.calls[i][1][-1]["content"])) for i in (1, 2)) == len(images(c.calls[0][1][-1]["content"])) == 3
    assert out["verdict"] == "not_on_list"


def test_a_413_on_one_page_is_a_refusal_not_a_crash():
    need("deye-0133")
    c = FakeClient([RequestTooLarge("HTTP 413")] * 30)
    out = check_list(c, PAIR, ["deye-0133"])
    assert out["verdict"] == "papers_silent"


def test_no_call_sends_more_than_8_pictures_the_token_factory_limit():
    # Nebius Token Factory, 25 Dec 2026, first live call: HTTP 400
    # "At most 8 image(s) may be provided in one prompt. (parameter=image)"
    from engine import ask
    assert ask.MAX_IMAGES_PER_CALL <= 8
    batches = ask.pack_batches([{"images": 1, "bytes": 10} for _ in range(20)])
    assert [len(b) for b in batches] == [8, 8, 4]
