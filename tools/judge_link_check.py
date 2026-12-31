"""Check the judge link on a site, for $0: https://<base>/#judge=<code>.

    python tools/judge_link_check.py --base=https://crossedpair.pages.dev/ --code=file:<path to the code file>

It opens the link in a headless browser, checks that the code left the address bar and stays after a reload, then
asks only the first step (the rows of the makers' lists: code only, no model call, no money). It prints the door the server
names in its reply: "judge" for a right code, "public" for a wrong one. The code is read from the file and is
never printed. Exit 0 only for "judge".
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

ASK = {"inverter": {"brand": "Victron Energy", "model": "MultiPlus-II 48/5000"},
       "battery": {"brand": "Deye", "model": "SE-G5.1 Pro-B"}}


def read_code(spec):
    if not spec.startswith("file:"):
        sys.exit("give --code=file:<path>; the code never goes on a command line")
    return Path(spec[5:]).read_text(encoding="utf-8").strip()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--code", required=True)
    a = ap.parse_args(argv)
    code = read_code(a.code)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--mute-audio"])
        page = b.new_page()
        page.goto(a.base.rstrip("/") + "/#judge=" + code, wait_until="networkidle")
        clean = code not in page.url and "judge" not in page.url
        page.reload(wait_until="networkidle")
        kept = page.evaluate("sessionStorage.getItem('cp_judge')") == code
        res = page.evaluate("""async ask => {
            const r = await fetch("/api/answer", { method: "POST", headers: { "Content-Type": "application/json",
              "X-Judge-Code": sessionStorage.getItem("cp_judge") || "" }, body: JSON.stringify(ask) });
            return await r.json(); }""", ASK)
        b.close()
    door = res.get("door") or "none"  # the server's own word; after 11 March the public also gets the row question
    out = {"door": door, "address_clean": clean, "kept_after_reload": kept, "paid_call": False}
    print(json.dumps(out))
    return 0 if door == "judge" and clean and kept else 1


if __name__ == "__main__":
    sys.exit(main())
