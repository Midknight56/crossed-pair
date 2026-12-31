"""Check the public README. $0, no network.

    python tools/check_readme.py          # prints the faults; exit 1 when there is one

1. Each link to a file in this repo points at a file or folder that exists.
2. Each row of the facts table equals the value read today from its file. Every fact below must have its row.
3. No dash between words (an em dash, an en dash, "--", or " - " between two words). Code is not checked.
4. No banned word: hype, "always right", private places and paths, names of the maker or of tools, key values.
5. The four judging criteria in the contest's exact words and order.
6. The story part (before the criteria) links the public forum thread, and each quote in it is in the saved copy of
   that thread (data/raw/story/thread-56450.json: kept out of git and of the public pack; without it, not checked).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CRITERIA = ["Technological Implementation", "Presentation & Documentation", "Potential Impact", "Quality of the Idea"]

BANNED = ["always right", "never wrong", "seamless", "revolutionary", "cutting edge", "cutting-edge", "game changer",
          "game-changer", "effortless", "powerful", "blazing", "world class", "world-class", "100%", "TO FILL"]

# A key name with a real value after it (a name alone, as code writes it, is fine)
KEY_VALUE = r"(API_KEY|JUDGE_CODE|TOKEN)\s*[=:]\s*['\"]?[A-Za-z0-9_\-]{12,}"


def extra_words():
    """(words, patterns) from our own private word list; the public copy has no such file, so it gives ([], [])."""
    path = ROOT / "tools" / "words_extra.json"
    if not path.exists():
        return [], []
    d = json.loads(path.read_text(encoding="utf-8"))
    return d["words"], d["patterns"]


def _read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def _find(path, pattern, group=1):
    m = re.search(pattern, _read(path))
    if not m:
        raise ValueError(f"{path}: no match for {pattern!r}")
    return m.group(group)


def _serve(name):
    from engine import serve
    return f"${getattr(serve, name):.2f}"


def _price(kind):
    from engine.ask import VISION_MODEL
    from engine.client import PRICES
    return f"${PRICES[VISION_MODEL][kind]:.2f}"


def _model():
    from engine.ask import VISION_MODEL
    return VISION_MODEL


def _live_days():
    from engine import serve
    first = json.loads(re.sub(r"//[^\n]*", "", _read("host/wrangler.jsonc")))["vars"]["PUBLIC_FIRST_DAY"]
    return f"{first} to {serve.PUBLIC_LAST_DAY.isoformat()}"


def _entries(path):
    """The entries of a data file, without its notes ("_about" and other keys that start with "_")."""
    return sum(not k.startswith("_") for k in json.loads(_read(path)))


def _json_log(path):
    text = _read(path)
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


R5 = "docs/CABLE-SECRET-RESULT-5.md"
LOG_TESTS = "docs/test-log/254-all-tests.txt"  # ours: with the saved model replies and the host build
LOG_PUBLIC = "docs/test-log/255-public-copy-tests.txt"  # a fresh public copy, set up by the README's steps
LOG_NO_NODE = "docs/test-log/256-public-copy-tests-no-node.txt"  # the same copy with no Node.js on the PATH
LOG_WIRES = "docs/test-log/137-wires.txt"
LOG_LABELS = "docs/test-log/138-label-room.txt"

# fact name -> (the file it is read from, how to read it today)
FACTS = {
    "Secret cables, test 5": (R5, lambda: _find(R5, r"(\d+) cables, \d+ calls")),
    "Wrong wires, secret test 5": (R5, lambda: _find(R5, r"1 Wrong wires \| 0 \| \*\*(\d+) of 15")),
    "Right answers, secret test 5": (R5, lambda: _find(R5, r"2 Right answers \|[^|]*\| \*\*(\d+) of 15")),
    "Refused, secret test 5": (R5, lambda: _find(R5, r"## The (\d+) refused rows")),
    "Wrong wires, first cable test (version 1)": (
        "docs/CABLE-TEST-RESULT.md", lambda: _find("docs/CABLE-TEST-RESULT.md", r"Wrong wires \| 0 \| \*\*(\d+)\*\*")),
    "Right answers, secret test 6": (
        "docs/CABLE-SECRET-RESULT-6.md", lambda: _find("docs/CABLE-SECRET-RESULT-6.md", r"\| HELD \| (\d+)")),
    "Right answers, secret test 7": (
        "docs/CABLE-SECRET-RESULT-7.md", lambda: _find("docs/CABLE-SECRET-RESULT-7.md", r"\| HELD \| \d+ \| (\d+)")),
    "Right answers, own manual test": (
        "docs/OWN-MANUAL-SECRET-RESULT.md", lambda: _find("docs/OWN-MANUAL-SECRET-RESULT.md", r"(\d+) of 15 right")),
    "Model": ("engine/ask.py", _model),
    "Price per 1 million tokens in": ("engine/client.py", lambda: _price("in")),
    "Price per 1 million tokens out": ("engine/client.py", lambda: _price("out")),
    "Judge share": ("engine/serve.py", lambda: _serve("JUDGE_SHARE_DOLLARS")),
    "Public share": ("engine/serve.py", lambda: _serve("PUBLIC_SHARE_DOLLARS")),
    "Public cap a day": ("engine/serve.py", lambda: _serve("PUBLIC_DAILY_CAP_DOLLARS")),
    "Hard stop": ("engine/serve.py", lambda: _serve("HARD_STOP_DOLLARS")),
    "Public live days": ("host/wrangler.jsonc", _live_days),
    "Maker lists held": ("data/lists.json", lambda: str(_entries("data/lists.json"))),
    "Manuals held": ("data/manuals.json", lambda: str(_entries("data/manuals.json"))),
    "Real pairs from maker lists": (
        "data/pairs.jsonl", lambda: str(sum(1 for l in _read("data/pairs.jsonl").splitlines() if l.strip()))),
    "Tests passed": (LOG_TESTS, lambda: _find(LOG_TESTS, r"(\d+) passed")),
    "Tests failed": (LOG_TESTS, lambda: "0" if not re.search(r"\d+ (failed|error)", _read(LOG_TESTS))
                     else _find(LOG_TESTS, r"(\d+) (?:failed|error)")),
    "Tests skipped": (LOG_TESTS, lambda: _find(LOG_TESTS, r"(\d+) skipped")),
    "Tests passed, fresh public copy": (LOG_PUBLIC, lambda: _find(LOG_PUBLIC, r"(\d+) passed")),
    "Tests skipped, fresh public copy": (LOG_PUBLIC, lambda: _find(LOG_PUBLIC, r"(\d+) skipped")),
    "Tests passed, fresh public copy with no Node.js": (LOG_NO_NODE, lambda: _find(LOG_NO_NODE, r"(\d+) passed")),
    "Tests skipped, fresh public copy with no Node.js": (LOG_NO_NODE, lambda: _find(LOG_NO_NODE, r"(\d+) skipped")),
    "Saved wire maps checked": (LOG_WIRES, lambda: str(_json_log(LOG_WIRES)["checked"])),
    "Saved wire maps wrong": (LOG_WIRES, lambda: str(len(_json_log(LOG_WIRES)["wrong"]))),
    "Pin name views checked": (LOG_LABELS, lambda: str(_json_log(LOG_LABELS)["shown"])),
    "Pin names cut or too close": (LOG_LABELS, lambda: str(_json_log(LOG_LABELS)["cut"])),
    "Host program size (MiB)": (
        "results/host/size.json", lambda: str(json.loads(_read("results/host/size.json"))["total_mib"])),
}


def _no_code(text):
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", text)


def _links(text):
    faults = []
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        if re.match(r"(https?:|mailto:|#)", target):
            continue
        path = target.split("#")[0]
        if not (ROOT / path).exists():
            faults.append(f"link to a missing file: {target}")
    return faults


def _table(text):
    rows = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("| ") and len(cells) == 3 and cells[0] in FACTS:
            rows[cells[0]] = cells
    return rows


def _facts(text, skip=()):
    faults, rows = [], _table(text)
    for name, (path, read) in FACTS.items():
        if name in skip:
            continue
        if name not in rows:
            faults.append(f"facts table has no row: {name}")
            continue
        try:
            now = read()
        except (OSError, ValueError, KeyError) as e:
            faults.append(f"{name}: cannot read {path}: {e}")
            continue
        value, where = rows[name][1], rows[name][2]
        if value != now:
            faults.append(f"{name}: README says {value!r}, {path} says {now!r}")
        if path not in where:
            faults.append(f"{name}: the row does not link {path}")
    return faults


def _dashes(text):
    faults = []
    for n, line in enumerate(_no_code(text).splitlines(), 1):
        if re.fullmatch(r"\s*\|[\s\-:|]+\|\s*", line):  # a table's line under its head
            continue
        if re.search("[\u2014\u2013]|\\w--\\w|\\w\\s+-{1,2}\\s+\\w", line):
            faults.append(f"dash between words, line {n}: {line.strip()[:80]}")
    return faults


def _banned(text):
    low = text.lower()
    words, patterns = extra_words()
    out = [f"banned word: {w!r}" for w in BANNED + words if w.lower() in low]
    out += [f"banned word: {m.group(0)!r}" for pat in patterns for m in re.finditer(pat, text, flags=re.I)]
    out += [f"key with a value: {m.group(0)[:20]!r}" for m in re.finditer(KEY_VALUE, text)]
    return out


def _criteria(text):
    head = "Judging criteria at a glance"
    if head not in text:
        return [f"no part named {head!r}"]
    part = text[text.index(head):]
    places = [part.find(f"**{c}.**") for c in CRITERIA]
    if -1 in places:
        return [f"criterion not named in bold as written: {CRITERIA[places.index(-1)]}"]
    return [] if places == sorted(places) else ["the four criteria are not in the contest's order"]


# A test inside the run cannot check these: the log is written after the run ends, so it still holds the last run
RUN_FACTS = ("Tests passed", "Tests failed", "Tests skipped", "Tests passed, fresh public copy", "Tests skipped, fresh public copy")


STORY_URL = "https://community.victronenergy.com/t/cerbo-gx-bms-can-2-deye-batteries/56450"
THREAD = ROOT / "data" / "raw" / "story" / "thread-56450.json"  # the thread's public JSON, read 30 Dec 2026


def story_part(text):
    """The text before the criteria: the true story the page opens on."""
    head = "Judging criteria at a glance"
    return text[:text.index(head)] if head in text else text


def _posts():
    import html as h
    posts = json.loads(THREAD.read_text(encoding="utf-8"))["post_stream"]["posts"]
    return [re.sub(r"\s+", " ", h.unescape(re.sub("<[^>]+>", " ", p["cooked"]))).strip() for p in posts]


def story_faults(text):
    part = story_part(text)
    if STORY_URL not in part:
        return ["the story does not link the forum thread"]
    part = next(p for p in part.split("\n\n") if STORY_URL in p)  # the story's own paragraph
    if not THREAD.exists():
        return []
    posts = _posts()
    out = []
    for q in re.findall(r'"([^"]{6,})"', part):
        q = q.rstrip(".,")
        if not any(q in p for p in posts):
            out.append(f"quote not in the thread: {q!r}")
    return out


def check(text, skip=()):
    return _links(text) + _facts(text, skip) + _dashes(text) + _banned(text) + _criteria(text) + story_faults(text)


def main():
    faults = check((ROOT / "README.md").read_text(encoding="utf-8"))
    print(json.dumps({"faults": faults, "facts": len(FACTS)}, indent=1))
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
