"""First test, before any screen. Two questions on real papers, scored against answers somebody else wrote.

Q1: for 12 real pairs plus the first case (Felicity and Deye), does the verdict match the makers' lists?
    Bar: 10 of 12 or better, and 0 wrong "yes".
Q2: for 3 pairs with public manuals, is the pin map right against the hand-made key (data/answer_key.json)?
    Bar (my pick): 0 wrong maps, and 2 of 3 or better matched.
Also measured: tokens, dollars and seconds for one manual page picture, and for each answer.

Run:  python tools/first_test.py            (live: needs the Token Factory key file)
      python tools/first_test.py --dry-run  (fake model, no network, no money: proves the harness)

Every row is written to results/first-test/ as it comes, then docs/FIRST-TEST.md is written.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import docs  # noqa: E402
from engine.ask import VISION_MODEL, check_list, read_wiring  # noqa: E402
from engine.client import BudgetStop, CostMeter, FakeClient, Ledger, NebiusClient  # noqa: E402
from engine.pages import rank_pages  # noqa: E402
from engine.score import score_verdict, score_wiring, tally  # noqa: E402



def _key_path(name, env):
    """Where a key file lies on this computer: the environment variable, else .keys.json in the repo root (git
    ignores it: {"nebius": "<path>", "nvidia": "<path>"}). The code never names the file. None: no key, no paid call."""
    import os
    if os.environ.get(env):
        return Path(os.environ[env])
    keys = ROOT / ".keys.json"
    if keys.exists():
        import json as _json
        where = _json.loads(keys.read_text(encoding="utf-8")).get(name)
        return Path(where) if where else None
    return None


KEY_FILE = _key_path("nebius", "NEBIUS_KEY_FILE")
from engine.serve import FREE_CREDIT_DOLLARS as FREE_DOLLARS, TEST_BUDGET_DOLLARS  # noqa: E402  one pool
OUT = ROOT / "results" / "first-test"

LISTS_BY_MAKER = {
    "deye": ["deye-0133", "deye-0002"],
    "pylontech": ["pylontech-2.38"],
    "solax": ["solax-2026-11-26"],
    "victron energy": ["victron-wiki"],
    "dyness": ["dyness-2026-07-15", "dyness-2024-02-22"],
    "byd": ["byd-lvs-1.11", "byd-hvb-1.6"],  # third test, 25 Dec 2026
}


def sum_calls(calls):
    """One answer may take several calls (big requests are split). Add them up."""
    out = {"calls": len(calls), "tokens_in": 0, "tokens_out": 0, "dollars": 0.0, "seconds": 0.0}
    for c in calls:
        out["tokens_in"] += c.get("tokens_in") or 0
        out["tokens_out"] += c.get("tokens_out") or 0
        out["dollars"] += c.get("dollars") or 0.0
        out["seconds"] += c.get("seconds") or 0.0
    out["seconds"] = round(out["seconds"], 1)
    return out

# Q2: which manual is side a and side b for each keyed pair.
WIRING = {
    "P00": ("felicity-ivem-lv", "deye-se-g10.2"),
    "P01": ("deye-sun-3-6k-sg04lp1-eu-2024", "pylontech-us3000c-ul"),
    "P03": ("victron-ve-can-bms-cable", "deye-se-g5.1-pro-b"),
}
PAGES_PER_MANUAL = 4


# Pre-test only (20 Dec 2026): NVIDIA's own free trial endpoint. Testing only, logged by NVIDIA:
# send only the makers' public lists and manuals. Costs $0; at most 40 requests a minute, we keep to 20.
NVIDIA = {
    "key_file": _key_path("nvidia", "NVIDIA_KEY_FILE"),
    "base_url": "https://integrate.api.nvidia.com/v1",
    "alias": {VISION_MODEL: "nvidia/nemotron-3.5-super-vl-120b-a12b"},
    "min_interval": 3.1,
}


def read_key(path=None):
    import os
    if os.environ.get("CROSSED_PAIR_NO_AI") == "1":  # a test run (tests/conftest.py): no key, so no paid call
        return None
    path = path or KEY_FILE
    if path is None or not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        return line.split("=", 1)[1].strip() if "=" in line and not line.startswith("ey") else line
    return None


# BYD keeps one list per battery family: the LVS list names only LVS, the HVB list names HVB, HVM+ and HVS+.
BYD_FAMILY = {"byd-lvs-1.11": ("LVS",), "byd-hvb-1.6": ("HVB", "HVM", "HVS")}


def lists_for(pair):
    ids = []
    for side in ("inverter", "battery"):
        for lid in LISTS_BY_MAKER.get(pair[side]["brand"].lower(), []):
            fam = BYD_FAMILY.get(lid)
            if fam and side == "battery" and not any(f in pair["battery"]["model"].upper() for f in fam):
                continue
            if lid not in ids:
                ids.append(lid)
    return ids


def load_pairs(which="first"):
    """first: the 13 pairs of the first test. second: the 38 pairs that the first test never ran."""
    if which == "third":  # 30 new pairs, truth rows read by a person before the run (data/pairs-third.jsonl)
        return [json.loads(x) for x in (ROOT / "data" / "pairs-third.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    rows = [json.loads(x) for x in (ROOT / "data" / "pairs.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    return [r for r in rows if r["first_test"] == (which == "first")]


# The bar of each set, written before its run (second: docs/SECOND-TEST-BAR.md, committed before the run).
BARS = {"first": (12, 10), "second": (38, 32), "third": (30, 24)}  # third: docs/THIRD-TEST-BAR.md


def setting_check(pair, ans):
    """A setting shown must match the paper. No setting printed: none may be shown."""
    shown = ans.get("setting")
    shown = None if shown in (None, "", "none", "None", "null") else str(shown).strip()
    truth = pair.get("setup")
    if truth is None:
        return "ok" if shown is None else "fault"
    if isinstance(truth, dict):  # a setting printed in a note (P67: DoD 80% or lower, Pylontech page 8 note c)
        if shown is None:
            return "ok"
        low = shown.lower()
        named = "dod" in low or "depth of discharge" in low
        return "ok" if named and "80" in low else "fault"
    value = shown.split(": ", 1)[1] if ": " in shown else shown  # "Battery Setup: 0" carries the column name
    return "ok" if value == str(truth) else "fault"


def write_row(name, row):
    folder = OUT / row["run"]
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / name, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def fake_client(meter):
    """Replies a careful model could give: refuse every list question, refuse every map. Proves the plumbing only."""
    silent = json.dumps({"verdict": "papers_silent", "evidence": [], "reason": "dry run"})
    wiring = json.dumps({"a_port": None, "b_port": None, "wires_answer": "papers_silent", "wires": None,
                         "must_not": [], "settings": [], "notes": "dry run"})
    probe = json.dumps({"pins": {}, "note": "dry run"})
    return FakeClient([probe] + [silent] * 200 + [wiring] * 10, meter=meter)


def probe_one_picture(client):
    """One manual page picture, one short question: tokens and cost of a picture, and can it read a pin table."""
    content = [{"type": "text", "text": "[doc deye-se-g10.2, page 21] Read the table 'Definition of PCS Port Pin'. "
                                        "Reply with JSON only: {\"pins\": {\"1\": \"label\", ...}}"},
               {"type": "image_url", "image_url": {"url": docs.data_url(docs.page_png("deye-se-g10.2", 21, 110))}}]
    reply = client.chat(VISION_MODEL, [{"role": "user", "content": content}])
    return reply


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", choices=["q1", "q2", "probe"], default=None)
    ap.add_argument("--provider", choices=["nebius", "nvidia"], default="nebius")
    ap.add_argument("--pairs", default=None, help="comma list of pair ids for Q1 only, such as P03 (one real case)")
    ap.add_argument("--report", default=None, help="file name in docs/ for the report")
    ap.add_argument("--set", choices=["first", "second", "third"], default="first",
                    help="first: the 13 pairs of the first test; second: the 38 pairs never run")
    ap.add_argument("--stop", type=float, default=None,
                    help="a lower stop line for this job, dollars of all test runs together (never above the test share)")
    ap.add_argument("--thinking", choices=["auto", "on", "off"], default="auto",
                    help="off sends chat_template_kwargs enable_thinking false; auto asks again with thinking on "
                         "only when the quick answer has no proof in code (part B, 25 Dec 2026)")
    args = ap.parse_args()
    only_pairs = set(args.pairs.split(",")) if args.pairs else None

    stamp = time.strftime("%Y%m%d-%H%M%S")
    meter = CostMeter()
    cap = TEST_BUDGET_DOLLARS if args.stop is None else min(args.stop, TEST_BUDGET_DOLLARS)
    ledger = Ledger(ROOT / "results" / "ledger.jsonl", FREE_DOLLARS, cap)
    mode = "dry run (fake model)" if args.dry_run else "live"
    if args.dry_run:
        client = fake_client(meter)
        run = f"dry-{stamp}"
    elif args.provider == "nvidia":
        key = read_key(NVIDIA["key_file"])
        if not key:
            print(f"No key file at {NVIDIA['key_file']}. Nothing was called.")
            return 2
        client = NebiusClient(key, meter=meter, ledger=None, base_url=NVIDIA["base_url"], model_alias=NVIDIA["alias"],
                              min_interval=NVIDIA["min_interval"], label="NVIDIA")
        run = f"nvidia-{stamp}"
        mode = "pre-test on NVIDIA's free endpoint (not Nebius): real spend $0; dollars shown are what Nebius would charge"
        print("Provider: NVIDIA free endpoint. Real spend $0. The Nebius ledger is not touched.")
        ids = client.models()
        want = NVIDIA["alias"][VISION_MODEL]
        if want not in ids:
            print(f"STOP: {want} is not in /v1/models. Models seen: {len(ids)}")
            return 3
        print(f"Model found: {want}")
    else:
        key = read_key()
        if not key:
            print(f"No key file at {KEY_FILE}. Nothing was called. Use --dry-run to test the harness.")
            return 2
        client = NebiusClient(key, meter=meter, ledger=ledger)
        run = f"live-{stamp}"
        print("Token Factory spend before the run (our own ledger of priced calls):", ledger.line())
        print("Live balance: read it in the console billing page; no balance API is verified yet.")
        ids = client.models()
        if VISION_MODEL not in ids:
            print(f"STOP: {VISION_MODEL} is not in /v1/models. Models seen: {len(ids)}")
            return 3
        print(f"Model found: {VISION_MODEL}")

    summary = {"run": run, "mode": mode, "provider": "fake" if args.dry_run else args.provider, "model": VISION_MODEL,
               "started": stamp, "thinking": args.thinking}
    try:
        if args.only in (None, "probe"):
            r = probe_one_picture(client)
            row = {"run": run, "kind": "probe", "doc": "deye-se-g10.2", "page": 21, "text": r["text"][:2000], "cost": r["cost"]}
            write_row("probe.jsonl", row)
            summary["probe"] = row

        if args.only in (None, "q1"):
            kinds, first_kind, q1 = [], None, []
            for pair in load_pairs(args.set):
                if only_pairs and pair["id"] not in only_pairs:
                    continue
                lids = lists_for(pair)
                ans = check_list(client, pair, lids, thinking=args.thinking)
                kind = score_verdict(pair["status"], ans["verdict"])
                row = {"run": run, "pair": pair["id"], "first_case": pair["first_case"],
                       "inverter": pair["inverter"], "battery": pair["battery"],
                       "truth": pair["status"], "truth_list": pair["list"], "truth_page": pair["page"],
                       "answer": ans["verdict"], "kind": kind, "evidence": ans["evidence"],
                       "downgraded": ans["downgraded"], "setting": ans.get("setting"), "link": ans.get("link"),
                       "reason": ans.get("reason"), "lists_sent": lids, "pictures": ans.get("pictures"), "batches": ans.get("batches"), "cost": sum_calls(ans["calls"]),
                       "raw_text": ans["raw_text"], "setting_check": setting_check(pair, ans),
                       "condition": ans.get("condition"), "note": ans.get("note"), "notes_reason": ans.get("notes_reason"),
                       "also_says": [n["text"] for n in ans.get("also_says", [])], "pages_sent": ans.get("pages_sent")}
                write_row("q1.jsonl", row)
                q1.append(row)
                if pair["first_case"]:
                    first_kind = kind
                else:
                    kinds.append(kind)
                print(f"Q1 {pair['id']}: truth {pair['status']}, answer {ans['verdict']} -> {kind}")
            t = tally(kinds)
            total, need = BARS[args.set]
            t["bar"] = f"{need} of {total} matched and 0 wrong yes"
            t["passed"] = t["matched"] >= need and t["wrong_yes"] == 0 and t["total"] == total
            if only_pairs:
                t["bar"] += " (not judged: only " + ", ".join(sorted(only_pairs)) + " were run)"
            t["first_case"] = first_kind
            t["settings_faults"] = sum(r["setting_check"] == "fault" for r in q1)
            summary["q1"] = t
            summary["q1_rows"] = q1

        if args.only in (None, "q2") and args.set == "first":
            key = json.loads((ROOT / "data" / "answer_key.json").read_text(encoding="utf-8"))
            pairs = {p["id"]: p for p in load_pairs()}
            q2 = []
            for pid, (a_doc, b_doc) in WIRING.items():
                pair = pairs[pid]
                a_pages = [p for p, _ in rank_pages(docs.page_texts(a_doc), top=PAGES_PER_MANUAL)]
                b_pages = [p for p, _ in rank_pages(docs.page_texts(b_doc), top=PAGES_PER_MANUAL)]
                link = {"P00": None, "P01": "CAN", "P03": "CAN"}[pid]
                ans = read_wiring(client, pair, a_doc, a_pages, b_doc, b_pages, link=link)
                s = score_wiring(key[pid], ans)
                row = {"run": run, "pair": pid, "key": {"wires_answer": key[pid]["wires_answer"], "wires": key[pid]["wires"]},
                       "answer": {k: ans[k] for k in ("a_port", "b_port", "wires_answer", "wires", "must_not", "settings", "notes")},
                       "downgraded": ans["downgraded"], "pages_sent": ans["pages_sent"],
                       "key_pages": {"a": key[pid]["a_port"]["pdf_page"], "b": key[pid]["b_port"]["pdf_page"]},
                       "result": s["result"], "must_not_found": s["must_not_found"], "cost": sum_calls(ans["calls"]),
                       "raw_text": ans["raw_text"]}
                write_row("q2.jsonl", row)
                q2.append(row)
                print(f"Q2 {pid}: key {key[pid]['wires_answer']}, answer {ans['wires_answer']} -> {s['result']}")
            res = [r["result"] for r in q2]
            summary["q2"] = {"total": len(res), "matched": res.count("matched"), "refused": res.count("refused"),
                             "wrong": res.count("wrong"), "bar": "0 wrong maps and 2 of 3 matched",
                             "passed": res.count("wrong") == 0 and res.count("matched") >= 2}
            summary["q2_rows"] = q2
    except BudgetStop as e:
        summary["stopped"] = str(e)
        print(str(e))

    summary["cost"] = meter.total()
    summary["ledger_after"] = ledger.line() if args.provider == "nebius" or args.dry_run else "Nebius ledger not touched (NVIDIA pre-test, $0)"
    (OUT / run).mkdir(parents=True, exist_ok=True)
    (OUT / run / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    if not args.dry_run:
        write_report(summary, args.report or ("FIRST-CASE.md" if only_pairs else None))
    print("Cost of this run:", json.dumps(meter.total()))
    print("After the run:", summary["ledger_after"])
    return 0


def _pair_name(r):
    return f"{r['inverter']['brand']} {r['inverter']['model']} + {r['battery']['brand']} {r['battery']['model']}"


def write_report(s, name=None):
    nv = s.get("provider") == "nvidia"
    if nv:
        L = ["# Pre-test on NVIDIA, " + s["run"], "",
             "**NVIDIA free endpoint, not Nebius. A hint only.** The real first test repeats on Nebius Token Factory when the free credit comes.", "",
             "Model: `nvidia/nemotron-3.5-super-vl-120b-a12b` at integrate.api.nvidia.com (the same model as `nvidia/Nemotron-3.5-Super-VL` on Nebius). "
             "Real spend: $0. Every dollar figure below is what the same tokens would cost on Nebius ($0.30 in, $0.90 out per 1M tokens, nebius.com/models, read 20 Dec 2026).", ""]
    else:
        L = [f"# First test, {s['run']}", "",
             f"Model: `{s['model']}` on Nebius Token Factory. Mode: {s['mode']}.", ""]
    if "stopped" in s:
        L += [f"**Stopped by the budget guard:** {s['stopped']}", ""]
    c = s["cost"]
    L += ["## Cost", "", "| Calls | Tokens in | Tokens out | Dollars | Seconds |", "| --- | --- | --- | --- | --- |",
          f"| {c['calls']} | {c['tokens_in']} | {c['tokens_out']} | {c['dollars']:.4f} | {c['seconds']:.1f} |", "",
          f"Ledger after the run: {s['ledger_after']}", ""]
    if "probe" in s:
        p = s["probe"]["cost"]
        L += ["## One manual page picture", "",
              f"Deye SE-G10.2 manual, page 21, at 110 dpi: {p['tokens_in']} tokens in, {p['tokens_out']} out, "
              f"${(p['dollars'] or 0):.5f}, {p['seconds']} s.", "", "Reply:", "", "```", s["probe"]["text"][:1500], "```", ""]
    q1r = s.get("q1_rows") or []
    pics = sum(r.get("pictures") or 0 for r in q1r)
    if pics:
        tin = sum(r["cost"]["tokens_in"] for r in q1r)
        L += ["## Tokens per page picture (list questions)", "",
              f"{pics} list page pictures in {sum(r['cost']['calls'] for r in q1r)} calls: {tin} tokens in, so about "
              f"{tin // pics} tokens in per picture with its label and the question. On Nebius that is about "
              f"${tin / pics * 0.30 / 1e6:.5f} a picture.", ""]
    if "q1" in s:
        t = s["q1"]
        L += ["## Q1: does the verdict match the makers' lists?", "",
              f"Bar: {t['bar']}. Result on the {t['total']}: matched {t['matched']}, refused {t['refused']}, "
              f"wrong yes {t['wrong_yes']}, wrong no {t['wrong_no']}. **{'PASS' if t['passed'] else 'UNDER THE BAR'}**. "
              f"First case: {t['first_case']}.", "",
              "| Pair | Inverter + battery | Truth (list, page) | Answer | Kind | Tokens in | Dollars | Seconds |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r in s["q1_rows"]:
            co = r["cost"]
            L.append(f"| {r['pair']}{' (first case)' if r['first_case'] else ''} | {_pair_name(r)} | {r['truth']} ({r['truth_list']}, {r['truth_page']}) "
                     f"| {r['answer']} | {r['kind']} | {co['tokens_in']} | {(co['dollars'] or 0):.4f} | {co['seconds']} |")
        L += ["", "Downgrades (a doubtful yes turned into a refusal by the checks):", ""]
        for r in s["q1_rows"]:
            if r["downgraded"]:
                L.append(f"- {r['pair']}: {'; '.join(r['downgraded'])}")
        L.append("")
    if "q2" in s:
        t = s["q2"]
        L += ["## Q2: is the pin map right against the manuals?", "",
              f"Bar: {t['bar']}. Matched {t['matched']}, refused {t['refused']}, wrong {t['wrong']}. "
              f"**{'PASS' if t['passed'] else 'UNDER THE BAR'}**.", "",
              "| Pair | Key | Answer wires | Result | Pages sent | Key pages | Tokens in | Dollars | Seconds |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r in s["q2_rows"]:
            co = r["cost"]
            kw = r["key"]["wires"] and ", ".join(f"{w['signal']} {w['a_pin']}-{w['b_pin']}" for w in r["key"]["wires"]) or r["key"]["wires_answer"]
            aw = r["answer"]["wires"] and ", ".join(f"{w['signal']} {w['a_pin']}-{w['b_pin']}" for w in r["answer"]["wires"]) or r["answer"]["wires_answer"]
            L.append(f"| {r['pair']} | {kw} | {aw} | {r['result']} | {json.dumps(r['pages_sent'])} | {r['key_pages']} "
                     f"| {co['tokens_in']} | {(co['dollars'] or 0):.4f} | {co['seconds']} |")
        L.append("")
    L += [f"Every row with the model's full reply: `results/first-test/{s['run']}/` (probe.jsonl, q1.jsonl, q2.jsonl, summary.json).", ""]
    name = name or ("PRE-TEST-NVIDIA.md" if nv else "FIRST-TEST.md")
    (ROOT / "docs" / name).write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
