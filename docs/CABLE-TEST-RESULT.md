# Cable test: the result

Run from the tag `cable-frozen` (eab2b81), in a clean copy, 25 Dec 2026, 2:56 PM. One run, 13 calls, $0.1364. Ledger after the run: $1.7352. Replies: `results/cable-test/live-20261225-145652.jsonl`. The pairs, keys and bars: [CABLE-TEST-BAR.md](CABLE-TEST-BAR.md).

## The bars are missed

| Bar | Needed | Result | Holds |
| --- | --- | --- | --- |
| Wrong wires | 0 | **2** (C5, C6) | **no** |
| Right answers | at least 11 of 13 | **9** | **no** |

So this version draws no cable for the public. No bar moves.

## The 13 rows

| Row | Key (inverter pin → battery pin) | Our answer | Score |
| --- | --- | --- | --- |
| C1 | CAN-H 7 → 4, CAN-L 8 → 5 | 7 → 4, 8 → 5 | right |
| C2 | 7 → 4, 8 → 5 | 7 → 4, 8 → 5 | right |
| C3 | 7 → 4, 8 → 5 | 7 → 4, 8 → 5 | right |
| C3a | 7 → 3, 8 → 4 | 7 → 3, 8 → 4 | right |
| C4 | 7 → 1, 8 → 2 | refused: a ground wire "NET-C (V-)" to "GND" threw the map away; the CAN wires were right | refused |
| C5 | 4 → 1, 5 → 2 | **4 → 2, 5 → 3** | **wrong** |
| C6 | 4 → 1, 5 → 2 | **4 → 2, 5 → 3** | **wrong** |
| C7 | 4 → 7, 5 → 8, two ports | both ports named, the person asked | right |
| S1 | 4 → 4, 5 → 5 | 4 → 4, 5 → 5 | right |
| S2 | 4 → 4, 5 → 5 | refused: "CAN Hi" was not read as CAN-H; the wires were right | refused |
| Q1 | the papers do not say | the papers do not say, with the reason | right |
| Q2 | the papers do not say | the papers do not say, with the reason | right |
| Q3 | the papers do not say | the papers do not say, with the reason | right |

## The four causes

| Row | Cause |
| --- | --- |
| C4 | Any wire between two other signals dropped the whole map, also a ground wire. |
| S2 | `norm_signal` did not know "CAN Hi" and "CAN Lo". |
| C5, C6 | The battery's pin table is a small picture printed from pin 8 down to pin 1 (WeCo p23, Deka p25, the same printed table). The model moved every label one cell. Code had no second witness for the pins, so it could not catch it. |

The two wrong rows are the worst result this test can give: a person who made that cable would join CAN-H to CAN-L's neighbour. The fix is the second witness: a pin carries a wire only when a second reading gives the same pin for the same label.

## After the run: version 2 of the cable reader ($0 checks)

### The text witness on the 13 saved replies

`python tools/witness_saved.py`. "same": the page's own text gives the same CAN-H and CAN-L pins as the reading. "none": the page's text has no pin for the label (a picture table; the second look decides). Every right row with a text table stays right. The two wrong rows (C5, C6) have no text table on the named page, so they can no longer pass on the reading alone.

| Row | Score of the run | Side | Page | Text witness CAN-H / CAN-L | Our reading | Verdict | Key |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | right | a | victron-gx-manual p94 | 7 / 8 | 7 / 8 | same | 7 / 8: same |
| C1 | right | b | pylontech-us3000c-ul p19 | 4 / 5 | 4 / 5 | same | 4 / 5: same |
| C2 | right | a | victron-gx-manual p88 | 1,7 / 2,8 | 7 / 8 | same | 7 / 8: same |
| C2 | right | b | byd-lvs-bmu-1.2 p2 | 4 / 5 | 4 / 5 | same | 4 / 5: same |
| C3 | right | a | victron-gx-manual p88 | 1,7 / 2,8 | 7 / 8 | same | 7 / 8: same |
| C3 | right | b | pytes-48100r-te-plus p14 | 4 / 5 | 4 / 5 | same | 4 / 5: same |
| C3a | right | a | victron-gx-manual p190 | 7 / 8 | 7 / 8 | same | 7 / 8: same |
| C3a | right | b | pytes-e-box-48100r-v1.4 p20 | 3 / 4 | 3 / 4 | same | 3 / 4: same |
| C4 | refused | a | victron-gx-manual p88 | 1,7 / 2,8 | 7 / 8 | same | 7 / 8: same |
| C4 | refused | b | weco-5k3-xp p73 | 1,4,8 / 2,5,7 | 1 / 2 | same | 1 / 2: same |
| C5 | wrong | a | deye-sun-3-6k-sg04lp1-eu-2024 p53 | 4 / 5 | 4 / 5 | same | 4 / 5: same |
| C5 | wrong | b | weco-5k3-xp p23 | - / - | 2 / 3 | none | 1 / 2: none |
| C6 | wrong | a | growatt-spf-3500-5000-es p8 | 4 / 5 | 4 / 5 | same | 4 / 5: same |
| C6 | wrong | b | deka-dd5300 p25 | - / - | 2 / 3 | none | 1 / 2: none |
| C7 | right | a | solis-s6-eh2p-lv p51 | 4 / 5 | 4 / 5 | same | 4 / 5: same |
| S1 | right | a | solis-s6-eh2p-lv p51 | 4 / 5 | 4 / 5 | same | 4 / 5: same |
| S1 | right | b | discover-helios p39 | 4 / 5 | 4 / 5 | same | 4 / 5: same |
| S2 | refused | a | solark-12k-2p-n p15 | 4 / 5 | 4 / 5 | same | 4 / 5: same |
| S2 | refused | b | pytes-48100r-te-plus p14 | 4 / 5 | 4 / 5 | same | 4 / 5: same |
| Q1 | right | b | deye-se-g10.2 p21 | - / - | 4 / 5 | none | -: silent key |
| Q2 | right | b | uz-l051100-a p12 | 1 / 5 | 1 / 5 | same | -: silent key |
| Q3 | right | a | luxpower-sna-3-6k p15 | 4 / 5 | 4 / 5 | same | -: silent key |

### How often the named page does not print the pins

`python tools/page_check.py`, on every saved real reply (the 13 test rows and every practice reply): 36 ports with one CAN-H and one CAN-L pin.

| Finding | Ports |
| --- | --- |
| The named page prints the pins (by its text) | 28 |
| Another page we sent prints them, the named page does not | **3** (all Luxpower LXP 3-6K: named page 9, the pins stand on page 7) |
| No page's text prints them (a picture table) | 5 |

Version 2 takes the page from the text, not from the reading: the page shown is the page that prints the pins.

### Practice of version 2 (Nebius, $0.0840 of the $0.10 limit)

NVIDIA's free endpoint answered HTTP 503 "content safety screening is temporarily unavailable" again, so practice ran on Nebius. Ledger after: $1.8192.

| Row | First run | Version 2 | What decided it |
| --- | --- | --- | --- |
| C5 | wrong | **right**, 4 → 1, 5 → 2 | both sides confirmed by page text (WeCo page 73 prints 1 and 2) |
| C4 | refused | **right**, 7 → 1, 8 → 2 | the ground wire is left out, the CAN wires stand |
| S2 | refused | **right**, 4 → 4, 5 → 5 | "CAN Hi" and "CAN Lo" now read |
| C6 | wrong | refused | the model's reply ran to the 16,384 token limit with no answer; no wire |
| X1 Luxpower LXP 3-6K | (practice) | unsure, no wire | the layouts were named by the paper's words "Red color switch" and "Blue color switch", but the blue layout was read as 3 and 4; the paper prints 4 and 5, no page confirms 3 and 4 |
| P03 | (practice) | the papers do not say | the model did not use the cable page this time |
| A pin table drawn by code, 1 to 8 and 8 to 1 | | same pins both ways (CAN-H 1, CAN-L 2) | the second look copies cells, code joins them, $0.0016 |

## Version 4 practice (28 Dec 2026, 8:41 to 8:50 PM, UTC-5)

Code: commit `e64db0c`. Tests: `docs/test-log/85-cable-4-red.txt` (11 failed), `85-cable-4-green.txt` (332 passed).

| Set | Rows | Right | Refused | Wrong | Calls | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| The 13 rows of the cable test | 13 | 13 | 0 | 0 | 14 | $0.1483 |
| The 15 spent secret rows (version 3) | 15 | 13 | 2 | 0 | 16 | $0.1823 |
| All | 28 | **26** | 2 | **0** | 30 | **$0.3306** of $0.50 |

Bar before a freeze: 0 wrong and at least 24 of 28 right. **It holds.**

| Row | Version 3 | Version 4 | Why |
| --- | --- | --- | --- |
| F02 | the papers do not say | **right**, 7 to 7, 8 to 8 | the question no longer means RJ45 only; one call |
| F10 | not sure (good refusal) | right, 6 to 1, 7 to 2 | the model read the Deka picture right this time; with 2, 3 it still refuses ($0 check below) |
| F12 | not sure | **right**, 4 to 7, 5 to 8 | the second reading of the cut table at 450 dpi reads the "S" in the pin column as 5: ours and the second agree |
| F13 | the papers do not say | not sure, no wire | the model now reads the 16 pin Dyness table as pins 12 and 13; the answer keeps only pins 1 to 8, so no map |
| F14 | the papers do not say | **right**, 1 to 1, 2 to 5 | the 16 pin COM plug now counts |
| F03 | right | the papers do not say | the model gave both ports (Victron VE.Can 7, 8 and Dyness 4, 5) but answered silent: it wanted a "BMS-Can" table. No side is silent, so the new proof rule does not ask again. A safe refusal. Found, not changed: a silent answer with both ports given could also be asked once more |

Checks at $0 on the real pages (free reader only, no call):

| Page | Our reading | Result |
| --- | --- | --- |
| Deka DD5300 p25 (F10) | 2, 3 (the model's misread of version 3) | differ: no wire |
| Deka DD5300 p25 | 1, 2 | same |
| GoodWe ES picture p19 (F12) | 4, 5 | same, by the second reading |
| GoodWe ES picture p19 | 4, 6 | differ: no wire |

## Version 5 practice

Run on 28 Dec 2026, 9:40 to 9:55 PM, branch `cable-5`, all 43 used rows. Cap $0.80; spent **$0.5481** (from 9:20 PM, the Deka check included). Ledger after: **$3.1076** of the $4.00 stop line.

| Set | Right | Refused | Wrong | Cost |
| --- | --- | --- | --- | --- |
| G01 to G11 (spent secret rows of version 4) | 11 of 11 | 0 | 0 | $0.1059 |
| G12, G13, G15 | 3 of 3 | 0 | 0 | $0.0612 |
| G14 | 1 of 1 | 0 | 0 | $0.0401 |
| 13 built-in rows | 13 of 13 | 0 | 0 | $0.1240 |
| F01 to F11 | 11 of 11 | 0 | 0 | $0.1057 |
| F12 to F15 | 3 of 4 | F13 | 0 | $0.0526 |
| **All 43** | **42** | **1** | **0** | **$0.4895** |

Bars: 0 wrong (holds), no pins from a port that is not for the battery (0 of the 37 answers that name an inverter port; checked against `schema.NOT_BATTERY_PORT`), at least 38 of 43 right (42). F13 is the same safe refusal as in version 4: the Dyness plug has 16 pins and its CAN pins are 12 and 13; the answer keeps only pins 1 to 8.

Witnesses used on the 74 sides that were checked: text layer 59, free reader 11, second reading of the cut 1, **second AI reading 3**.

Repairs, one test file: `tests/test_cable_5.py` (red log `docs/test-log/88-cable-5-red.txt`, green log `88-cable-5-green.txt`, free page checks `88-cable-5-free-checks.txt`).

| Fault (rows) | Repair |
| --- | --- |
| Pins from a PARALLEL port (G07, G13) | `schema.NOT_BATTERY_PORT`: an inverter port named parallel, meter, CT, DRM, EMS, Ethernet, LAN, debug, sync, dry or Wi-Fi is never its battery port. Only such a port: `cable._wrong_port_again` asks once more with up to 4 more pages (beside it and the next ranked); still none: unsure, `how: wrong_port` |
| The table goes on to the next page (G07, G13) | `cable.with_next_pages`: a sent page whose words hold CAN-H and CAN-L takes its next page along when that page holds them too (at most 2 for a manual) |
| Pin table on its side, special hyphen (G01, G02, G12) | the text layer agrees: the free reader can no longer outvote it (`witness.find_page`) |
| "CANH---pin1" (G03, G04) | `witness.inline_read`: pins written in words, every hyphen made the same, words grouped in lines by their height; on a page with two pairs only the pair whose line starts with the port name counts, and one name with two pairs gives none (Sofar p16 prints "CAN port" for the inverter, 1, 2, and for the battery end, 4, 5) |
| Silent against its own pins (G10) | `schema.validate_wiring`: both ports hold one CAN-H and one CAN-L: the code joins them and the witness check runs. Also `norm_signal("CANH1")` is CAN-H |
| A reply that runs on (G14) | `ask.read_wiring`: after two cut replies, one ask with only the pin page of each side |
| Second AI reading | `witness.second_ai`: one page cut large around its labels, the side and the port named, no first answer in it; only when our readers find nothing or the free reader differs; never against a text layer that differs |
| Live: HTTP 400 "At most 8 image(s) may be provided in one prompt" | `ask._read_wiring` leaves out the lowest-ranked page of the longer side until 8 pictures fit |

**Part 6, written down as the job asks:** on Deka DD5300 page 25 the first reading of version 3 gave CAN-H 2, CAN-L 3; the second AI reading gave **1, 2**, as the paper prints (`tools/second_ai_check.py`, `results/second-ai-deka-p25.json`, $0.0006). It did not make the same mistake, so `witness.SECOND_AI_PICTURES = True`: it serves picture pages and pages with a text layer. One page is a small test; the practice used it 3 times. A first try with a 300 token limit came back cut after `{"can_h":` (the model thinks first), so the limit is 2,000.
