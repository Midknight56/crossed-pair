# First test, live-20261225-073442

Model: `nvidia/Nemotron-3.5-Super-VL` on Nebius Token Factory. Mode: live.

## Cost

| Calls | Tokens in | Tokens out | Dollars | Seconds |
| --- | --- | --- | --- | --- |
| 25 | 229057 | 84642 | 0.1439 | 256.5 |

Ledger after the run: used $0.1656 / free $25.00 for both entries (our tests may use: $2.00, left for us: $1.8344)

## One manual page picture

Deye SE-G10.2 manual, page 21, at 110 dpi: 641 tokens in, 545 out, $0.00068, 2.438 s.

Reply:

```
{"pins": {"1": "485-B", "2": "485-A", "3": "-", "4": "CANH", "5": "CANL", "6": "-", "7": "485-A", "8": "485-B"}}
```

## Tokens per page picture (list questions)

125 list page pictures in 21 calls: 209326 tokens in, so about 1674 tokens in per picture with its label and the question. On Nebius that is about $0.00050 a picture.

## Q1: does the verdict match the makers' lists?

Bar: 10 of 12 matched and 0 wrong yes. Result on the 12: matched 10, refused 1, wrong yes 0, wrong no 1. **PASS**. First case (Felicity and Deye): matched.

| Pair | Inverter + battery | Truth (list, page) | Answer | Kind | Tokens in | Dollars | Seconds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P00 (first case) | Felicity IVEM5048-LV + Deye SE-G10.2 | not_on_list (deye-0002, 1) | not_on_list | matched | 14783 | 0.0118 | 20.4 |
| P01 | Deye SUN-5K-SG04LP1-EU + Pylontech US3000C | on_list (deye-0133, 3) | on_list | matched | 35039 | 0.0217 | 32.5 |
| P02 | Deye SUN-8K-SG05LP1-EU + BYD Battery-Box LV Flex Lite | on_list (deye-0133, 2) | not_on_list | wrong_no | 14793 | 0.0127 | 21.4 |
| P03 | Victron Energy MultiPlus-II 48/5000 + Deye SE-G5.1 Pro-B | on_list (deye-0002, 1) | on_list | matched | 16226 | 0.0122 | 27.4 |
| P04 | Growatt SPF 5000 ES + Deye SE-G10.2 | on_list (deye-0002, 1) | on_list | matched | 14785 | 0.0113 | 26.2 |
| P05 | Voltronic Power Axpert VM III 5kW 48V + Deye SE-G10.2 | on_list (deye-0002, 1) | on_list | matched | 14795 | 0.0086 | 14.9 |
| P06 | MUST PV1800 VHM 5.5KW + Pylontech US3000C | on_list (pylontech-2.38, 7) | on_list | matched | 20213 | 0.0086 | 9.5 |
| P07 | Felicity IVEM5048-LV + Pylontech US3000C | not_on_list (pylontech-2.38, 4-8) | not_on_list | matched | 20209 | 0.0068 | 3.8 |
| P08 | Deye SUN-5K-SG04LP1-EU + Felicity any Felicity battery | not_on_list (deye-0133, 2-10) | not_on_list | matched | 14789 | 0.0065 | 7.9 |
| P09 | Felicity IVEM5048-LV + SolaX LD53 | not_on_list (solax-2026-11-26, 1) | not_on_list | matched | 1499 | 0.0025 | 7.7 |
| P10 | SMA Solar Technology AG Sunny Island SI 6.0-H + Pylontech Force L2 | excluded (pylontech-2.38, 8) | excluded | matched | 20208 | 0.0087 | 12.8 |
| P11 | GoodWe GW-ES + Pylontech UF5000 | excluded (pylontech-2.38, 8) | papers_silent | refused | 20204 | 0.0096 | 14.9 |
| P12 | Victron Energy MultiPlus-II 48/5000 + Felicity any Felicity battery | not_on_list (victron-wiki, web page) | not_on_list | matched | 1783 | 0.0023 | 7.0 |

Downgrades (a doubtful yes turned into a refusal by the checks):

- P01: on_list: no quote was found on the page it names
- P11: on_list: no quote was found on the page it names

## Q2: is the pin map right against the manuals?

Bar: 0 wrong maps and 2 of 3 matched. Matched 2, refused 1, wrong 0. **PASS**.

| Pair | Key | Answer wires | Result | Pages sent | Key pages | Tokens in | Dollars | Seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P00 | papers_silent | papers_silent | matched | {"felicity-ivem-lv": [16, 2, 11, 6], "deye-se-g10.2": [6, 21, 9, 7]} | {'a': 16, 'b': 21} | 7432 | 0.0045 | 8.9 |
| P01 | CAN-H 4-4, CAN-L 5-5 | papers_silent | refused | {"deye-sun-3-6k-sg04lp1-eu-2024": [53, 34, 37, 16], "pylontech-us3000c-ul": [19, 37, 18, 17]} | {'a': 53, 'b': 19} | 5556 | 0.0071 | 19.7 |
| P03 | CAN-H 7-4, CAN-L 8-5 | CANH 7-4, CANL 8-5 | matched | {"victron-ve-can-bms-cable": [1], "deye-se-g5.1-pro-b": [9, 26, 11, 10]} | {'a': 1, 'b': 10} | 6102 | 0.0083 | 19.2 |

Every row with the model's full reply: `results/first-test/live-20261225-073442/` (probe.jsonl, q1.jsonl, q2.jsonl, summary.json).

## What I found when I read the answers myself (25 Dec 2026)

| Finding | Proof | What it means |
| --- | --- | --- |
| The vision model reads a pin table that exists only as a picture | Probe: Deye SE-G10.2 page 21 read as 1 485-B, 2 485-A, 4 CANH, 5 CANL, 7 485-A, 8 485-B. The page's extracted text has no "CANH" | The core idea works. 641 tokens in, $0.00068 for one page |
| P02 is a wrong "no", and our truth row is right | Page 1 of deye-0133 says "SUN-(3.6-8)K-SG05LP1-EU". The model quoted "SUN-(3-6)K-SG05LP1-EU", which is not on the page. It made the same misreading in P00 | The model misreads small range numbers at 110 dpi. A wrong "no" is not the worst case, but it is still wrong |
| The quote check is loose | It asks only that each word of a quote is somewhere on the page. The made-up "(3-6)" quote passed. A strict check (words side by side, in order) would also have refused the right yes of P01 and P06, because table rows come out of the PDF in another order | Not changed after the test. A tighter yes check is a next step: the pair's own model names must be in a checked quote |
| P11 refused instead of "not compatible" | The model said "on the list" with no quote on the page it named; the check turned it into a refusal | The guard did its job: a doubtful yes became a refusal |
| P01 pin map refused | The engine refused a ground wire that joined GND_485 to CAN-GND, so the whole map became "the papers do not say" | Safe. The two CAN wires were right in the raw reply |
| Two limits found on the first live calls | HTTP 400 "At most 8 image(s) may be provided in one prompt"; a reply cut at 4,096 output tokens came back empty because the model thinks first | Fixed before this run: 8 pictures a call, 16,384 output tokens, a cut reply is a refusal |

Cost of one answer: Q1 answers cost $0.0023 to $0.0217, $0.0095 on average (13 answers). Seconds per answer: 3.8 to 32.5. The engine's estimate of $0.05 an answer is 5 times the average and 2.3 times the most expensive.
