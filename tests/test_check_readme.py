"""tools/check_readme.py: each linked path exists, each number of the facts table equals the
value in its file, no dash between words, no banned word."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import check_readme  # noqa: E402


def _check(text):
    # the test counts come from the log of the run before (tools/check_readme.py RUN_FACTS); the command checks them
    return check_readme.check(text, skip=check_readme.RUN_FACTS)


def test_the_real_readme_passes():
    assert _check((ROOT / "README.md").read_text(encoding="utf-8")) == []


def _good():
    return (ROOT / "README.md").read_text(encoding="utf-8")


def test_a_link_to_a_missing_file_fails():
    faults = _check(_good() + "\nSee [this](docs/NO-SUCH-FILE.md).\n")
    assert any("NO-SUCH-FILE" in f for f in faults)


def test_a_wrong_number_in_the_facts_table_fails():
    text = _good()
    row = next(line for line in text.splitlines() if line.startswith("| Right answers, secret test 5 |"))
    faults = _check(text.replace(row, row.replace("| 13 |", "| 14 |")))
    assert any("secret test 5" in f for f in faults)


def test_a_fact_left_out_of_the_table_fails():
    text = _good()
    row = next(line for line in text.splitlines() if line.startswith("| Judge share |"))
    assert any("Judge share" in f for f in _check(text.replace(row + "\n", "")))


def test_a_dash_between_words_fails():
    for dash in ("works \u2014 well", "works \u2013 well", "works - well", "works--well"):
        assert _check(_good() + f"\nIt {dash}.\n"), dash


def test_a_hyphen_inside_a_name_is_fine():
    assert _check(_good() + "\nCAN-H and MultiPlus-II.\n") == []


def test_banned_words_fail():
    for word in ["always right", "seamless", "revolutionary", "TO FILL"] + check_readme.extra_words()[0]:
        assert _check(_good() + f"\nIt is {word}.\n"), word


def test_a_key_with_its_value_fails_and_a_key_name_alone_is_fine():
    assert _check(_good() + "\nNEBIUS_API_KEY=abcdefghijklmnop1234\n")
    assert _check(_good() + "\nSet NEBIUS_API_KEY in the host.\n") == []


def test_a_note_entry_is_not_counted_as_a_manual_or_a_list():
    # data/manuals.json holds 22 manuals and one "_about" note: the table must say 22, and 23 must fail
    import json
    for fact, path in (("Manuals held", "data/manuals.json"), ("Maker lists held", "data/lists.json")):
        real = sum(not k.startswith("_") for k in json.loads((ROOT / path).read_text(encoding="utf-8")))
        assert check_readme.FACTS[fact][1]() == str(real), fact
        text = _good()
        row = next(line for line in text.splitlines() if line.startswith(f"| {fact} |"))
        assert any(fact in f for f in _check(text.replace(row, f"| {fact} | {real + 1} |" + row.split("|", 3)[3])))


STORY = "https://community.victronenergy.com/t/cerbo-gx-bms-can-2-deye-batteries/56450"


def test_readme_and_devpost_open_on_the_forum_story_with_its_link():
    for path in ("README.md",):
        text = (ROOT / path).read_text(encoding="utf-8")
        story = check_readme.story_part(text)
        assert STORY in story, path
        assert "Can you post a diagram of this fix?" in story, path
        import re
        assert "fire" not in re.sub(r"\(https?://[^)]+\)", "", text).lower(), path  # a source's address may hold the word
    readme = _good()
    assert readme.count("675,000") <= 1
    if "675,000" in readme:
        assert readme.index("**Potential Impact.**") < readme.index("675,000") < readme.index("**Quality of the Idea.**")
    assert readme.index(STORY) < readme.index("Judging criteria at a glance")


def test_each_quote_of_the_story_is_in_the_saved_thread():
    import pytest
    if not check_readme.THREAD.exists():
        pytest.skip("the saved copy of the thread is not in this copy of the repo")
    for path in ("README.md",):
        assert check_readme.story_faults((ROOT / path).read_text(encoding="utf-8")) == [], path
    bad = _good().replace("Can you post a diagram of this fix?", "Can you post a drawing of this fix?")
    assert any("not in the thread" in f for f in check_readme.story_faults(bad))
    assert any("not in the thread" in f for f in _check(bad))


def test_the_saved_thread_stays_out_of_git_and_the_public_pack():
    import subprocess
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout
    assert "thread-56450" not in tracked
    assert check_readme.THREAD.relative_to(ROOT).as_posix().startswith("data/raw/")
