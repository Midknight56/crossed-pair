# First test, live-20261225-080016

Model: `nvidia/Nemotron-3.5-Super-VL` on Nebius Token Factory. Mode: live.

## Cost

| Calls | Tokens in | Tokens out | Dollars | Seconds |
| --- | --- | --- | --- | --- |
| 89 | 1336068 | 273106 | 0.6466 | 729.4 |

Ledger after the run: used $0.8657 / free $25.00 for both entries (our tests may use: $1.16, left for us: $0.2943)

## Tokens per page picture (list questions)

654 list page pictures in 89 calls: 1336068 tokens in, so about 2042 tokens in per picture with its label and the question. On Nebius that is about $0.00061 a picture.

## Q1: does the verdict match the makers' lists?

Bar: 32 of 38 matched and 0 wrong yes. Result on the 38: matched 35, refused 0, wrong yes 1, wrong no 2. **UNDER THE BAR**. First case (Felicity and Deye): None.

| Pair | Inverter + battery | Truth (list, page) | Answer | Kind | Tokens in | Dollars | Seconds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P13 | Deye SUN-12K-SG04LP3-EU + Dyness B4850 | on_list (deye-0133, 3) | on_list | matched | 66528 | 0.0359 | 47.7 |
| P14 | Deye SUN-6K-SG04LP1-EU + Wattsonic Li-LV battery series | on_list (deye-0133, 10) | on_list | matched | 21804 | 0.0126 | 15.2 |
| P15 | Deye SUN-6K-SG04LP1-EU + Sacred Sun SSIFP48100A | on_list (deye-0133, 10) | on_list | matched | 21812 | 0.0214 | 35.4 |
| P16 | Growatt SPF 5000 ES + Pylontech US5000 | on_list (pylontech-2.38, 6) | on_list | matched | 29616 | 0.0113 | 7.6 |
| P17 | SRNE HF series + Pylontech US3000C | on_list (pylontech-2.38, 7) | on_list | matched | 29610 | 0.0161 | 18.0 |
| P18 | Victron Energy MultiPlus 48V (via Venus OS) + Pylontech US3000C | on_list (pylontech-2.38, 4) | on_list | matched | 31052 | 0.0127 | 10.1 |
| P19 | Growatt SPF 5000 ES + SolaX LD53 | on_list (solax-2026-11-26, 1) | on_list | matched | 2089 | 0.0026 | 5.1 |
| P20 | Deye SUN-5K-SG04LP1-EU + MUST any MUST battery | not_on_list (deye-0133, 2-10) | not_on_list | matched | 21798 | 0.0094 | 8.0 |
| P21 | Solis S6-EH1P6K-L-EU + Dyness PowerBrick | on_list (dyness-2026-07-15, 1) | on_list | matched | 44705 | 0.0223 | 23.9 |
| P22 | GoodWe GW5048D-ES + Dyness DL5.0C | on_list (dyness-2026-07-15, 1) | on_list | matched | 44702 | 0.0270 | 35.8 |
| P23 | Growatt SPF 6000 ES Plus + Dyness Powerbox G2 | on_list (dyness-2026-07-15, 1) | on_list | matched | 44705 | 0.0233 | 26.1 |
| P24 | Victron Energy MultiPlus-II 48/5000 + Dyness PowerBrick Pro | on_list (dyness-2026-07-15, 1) | on_list | matched | 46144 | 0.0252 | 29.7 |
| P25 | Luxpower LXP Hybrid 6K + Dyness DL5.0C Pro | on_list (dyness-2026-07-15, 1) | on_list | matched | 44702 | 0.0198 | 18.1 |
| P26 | MUST PV18 5kW + Dyness PowerDepot G2 | on_list (dyness-2026-07-15, 1) | not_on_list | wrong_no | 44696 | 0.0262 | 31.2 |
| P27 | SRNE HT4850S80 + Dyness STACK LV | on_list (dyness-2026-07-15, 1) | on_list | matched | 44696 | 0.0250 | 28.6 |
| P28 | Voltronic Power Axpert VM III 5KW + Dyness Powerbox G3 | on_list (dyness-2026-07-15, 1) | on_list | matched | 44705 | 0.0244 | 33.7 |
| P29 | Studer Xtender 48V + Dyness DL5.0F | on_list (dyness-2026-07-15, 1) | on_list | matched | 44699 | 0.0242 | 28.2 |
| P30 | Schneider Electric Conext XW Pro + Dyness PowerBrick Plus | on_list (dyness-2026-07-15, 1) | on_list | matched | 44690 | 0.0194 | 23.6 |
| P31 | SMA Solar Technology AG Sunny Island SI 6.0H-12 + Dyness PowerBrick | on_list (dyness-2026-07-15, 1) | on_list | matched | 44711 | 0.0229 | 23.7 |
| P32 | Deye SUN-6K-SG04LP1-EU + Dyness PowerBrick SC | on_list (dyness-2026-07-15, 1) | not_on_list | wrong_no | 66518 | 0.0353 | 48.1 |
| P33 | Felicity IVEM5048-LV + Dyness PowerBrick | not_on_list (dyness-2026-07-15, 1) | not_on_list | matched | 44696 | 0.0174 | 12.1 |
| P34 | Felicity IVEM5048-LV + Dyness B4850 | not_on_list (dyness-2024-02-22, 3-19) | not_on_list | matched | 44702 | 0.0172 | 17.8 |
| P35 | SMA Solar Technology AG Sunny Island SI 6.0H-12 + Dyness A48100 | not_on_list (dyness-2024-02-22, 10) | not_on_list | matched | 44720 | 0.0257 | 37.4 |
| P36 | Easun Power any Easun Power inverter + Dyness PowerBrick | not_on_list (dyness-2026-07-15, 1) | not_on_list | matched | 44690 | 0.0182 | 24.5 |
| P37 | PowMr any PowMr inverter + Dyness DL5.0C | not_on_list (dyness-2026-07-15, 1) | not_on_list | matched | 44690 | 0.0163 | 11.6 |
| P38 | Anenji any Anenji inverter + Dyness PowerBrick Pro | not_on_list (dyness-2026-07-15, 1) | not_on_list | matched | 44693 | 0.0157 | 16.8 |
| P39 | Easun Power any Easun Power inverter + Pylontech US3000C | not_on_list (pylontech-2.38, 4-8) | not_on_list | matched | 29614 | 0.0100 | 4.7 |
| P40 | PowMr any PowMr inverter + Pylontech US5000 | not_on_list (pylontech-2.38, 4-8) | not_on_list | matched | 29611 | 0.0099 | 4.7 |
| P41 | Anenji any Anenji inverter + Pylontech US3000C | not_on_list (pylontech-2.38, 4-8) | not_on_list | matched | 29614 | 0.0096 | 3.4 |
| P42 | Easun Power any Easun Power inverter + Deye SE-G5.1 Pro-B | not_on_list (deye-0002, 1) | not_on_list | matched | 21794 | 0.0111 | 16.5 |
| P43 | PowMr any PowMr inverter + Deye SE-G10.2 | not_on_list (deye-0002, 1) | not_on_list | matched | 21788 | 0.0100 | 14.0 |
| P44 | Felicity IVEM5048-LV + Deye SE-G5.1 Pro-B | not_on_list (deye-0002, 1) | not_on_list | matched | 21798 | 0.0115 | 13.1 |
| P45 | Easun Power any Easun Power inverter + SolaX LD53 | not_on_list (solax-2026-11-26, 1) | not_on_list | matched | 2086 | 0.0023 | 4.4 |
| P46 | Deye SUN-5K-SG04LP1-EU + Easun Power any Easun Power battery | not_on_list (deye-0133, 2-10) | not_on_list | matched | 21806 | 0.0083 | 6.4 |
| P47 | Victron Energy MultiPlus-II 48/5000 + PowMr any PowMr battery | not_on_list (victron-wiki, web page) | not_on_list | matched | 1853 | 0.0019 | 3.7 |
| P48 | SMA Solar Technology AG Sunny Island SI 4.4-M + Pylontech Force L1 | excluded (pylontech-2.38, 8) | excluded | matched | 29615 | 0.0123 | 12.7 |
| P49 | GoodWe GW-ES + Pylontech Pelio-L | excluded (pylontech-2.38, 8) | on_list | wrong_yes | 29608 | 0.0107 | 7.4 |
| P50 | Growatt SPF 5000 ES + Dyness A48100 | on_list (dyness-2024-02-22, 7) | on_list | matched | 44708 | 0.0212 | 20.6 |

Downgrades (a doubtful yes turned into a refusal by the checks):

- P22: on_list: no quote was found on the page it names

Every row with the model's full reply: `results/first-test/live-20261225-080016/` (probe.jsonl, q1.jsonl, q2.jsonl, summary.json).

## Result in one line

**UNDER THE BAR.** 35 of 38 matched (bar 32), but 1 wrong "yes" (bar 0). No screen is started. Spend this run $0.6466; this job so far $0.7001 of its $1.00 (ledger $0.8657).

## The three wrong rows, read by hand (25 Dec 2026)

| Pair | Truth | Answer | Cause | A possible fix (not made, not run) |
| --- | --- | --- | --- | --- |
| **P49** GoodWe GW-ES + Pylontech Pelio-L | not compatible: page 4 marks GW-ES/ES-C10 with footnote h; page 8 says h is "not compatible with Pelio-L and UF5000" | **on the list: WRONG YES** | The model quoted "GW-ES/ES-C10h", so it saw the mark, but it did not follow it to page 8 | A rule in code: a yes is refused when any page of the same list says "not compatible" on a line that names the battery model. Plus one prompt line: follow every footnote mark to its note |
| P32 Deye SUN-6K-SG04LP1-EU + Dyness PowerBrick SC | on the Dyness 2026 sheet (row "SUN-3/3.6/5/6K-SG03/04LP1-EU") | not on the list: wrong no | MY BUG: the sheet's text layer has 9,378 characters and `TEXT_LAYER_CHARS` cut it at 8,000. The Deye row starts at character 9,025 | Send the whole text layer, or cut it to match each tile |
| P26 MUST PV18 5kW + Dyness PowerDepot G2 | on the Dyness 2026 sheet (row "PV18 2-5kW/PH18 2-5.5KW") | not on the list: wrong no | The row was in the text layer (character 2,590), and the model still quoted "PVB 2-5kW", which is not on the page | None proven. Possibly send each tile with only its own part of the text |

The quote check did its job on P26: the made-up quote is marked not checked.
