"""Do the manuals' and the lists' own addresses answer? Reads data/manuals.json and data/lists.json; asks each address
for its first 1 KB (no AI call, no money); writes docs/manual-links.md and data/link_ok.json (the addresses the page
links: "links" for the manuals, "lists" for the lists).

    python tools/check_links.py
"""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def answers(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-1023"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            head = r.read(1024)
            kind = "pdf" if head.startswith(b"%PDF") else (r.headers.get("Content-Type") or "").split(";")[0]
            return r.status, kind
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:  # noqa: BLE001  a name that does not resolve, a timeout: written down as such
        return 0, type(e).__name__


def main():
    rows, ok, ok_lists = [], {}, {}
    for name, into in (("manuals.json", ok), ("lists.json", ok_lists)):
        d = json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))
        for doc, m in d.items():
            if not isinstance(m, dict) or not m.get("url"):
                continue
            status, kind = answers(m["url"])
            good = status in (200, 206) and kind in ("pdf", "text/html", "application/pdf")
            rows.append((doc, status, kind, "yes" if good else "NO", m["url"]))
            if good:
                into[doc] = {"url": m["url"], "pdf": kind in ("pdf", "application/pdf")}
            time.sleep(0.5)
    day = time.strftime("%Y-%m-%d")
    lines = [f"# Do the manuals' and lists' addresses answer? ({day})", "",
             f"{len(ok) + len(ok_lists)} of {len(rows)} answer. The page links only those that answer.", "",
             "| Manual | HTTP | Kind | Answers | Address |", "| --- | --- | --- | --- | --- |"]
    lines += [f"| {a} | {b} | {c} | {e} | {u} |" for a, b, c, e, u in rows]
    (ROOT / "docs" / "manual-links.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (ROOT / "data" / "link_ok.json").write_text(json.dumps({"checked": day, "links": ok, "lists": ok_lists}, indent=1) + "\n", encoding="utf-8")
    print(f"{len(ok) + len(ok_lists)} of {len(rows)} answer")
    for r in rows:
        if r[3] == "NO":
            print("NO", r[0], r[1], r[2])


if __name__ == "__main__":
    main()
