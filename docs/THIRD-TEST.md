# First test, live-20261225-090857

Model: `nvidia/Nemotron-3.5-Super-VL` on Nebius Token Factory. Mode: live.

## Cost

| Calls | Tokens in | Tokens out | Dollars | Seconds |
| --- | --- | --- | --- | --- |
| 33 | 538395 | 233957 | 0.3721 | 571.0 |

Ledger after the run: used $1.2378 / free $25.00 for both entries (our tests may use: $1.87, left for us: $0.6322)

## Tokens per page picture (list questions)

155 list page pictures in 33 calls: 538395 tokens in, so about 3473 tokens in per picture with its label and the question. On Nebius that is about $0.00104 a picture.

## Q1: does the verdict match the makers' lists?

Bar: 24 of 30 matched and 0 wrong yes. Result on the 30: matched 23, refused 6, wrong yes 1, wrong no 0. **UNDER THE BAR**. First case (Felicity and Deye): None.

| Pair | Inverter + battery | Truth (list, page) | Answer | Kind | Tokens in | Dollars | Seconds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P51 | Kostal PLENTICORE plus G2 10 + Pylontech Powercube-X2 | excluded (pylontech-2.38, 1) | papers_silent | refused | 13120 | 0.0187 | 37.6 |
| P52 | Kostal PLENTICORE G3 10 + Pylontech Force-H1 | excluded (pylontech-2.38, 1) | excluded | matched | 13117 | 0.0167 | 36.3 |
| P53 | SMA Sunny Boy Storage 5.0 + Pylontech Force-H1 | excluded (pylontech-2.38, 1) | not_on_list | matched | 17208 | 0.0168 | 33.4 |
| P54 | SMA Sunny Boy Storage 6.0 + Pylontech Powercube-H2 | excluded (pylontech-2.38, 1) | not_on_list | matched | 17210 | 0.0151 | 24.0 |
| P55 | SMA Sunny Island X 50 + Pylontech Force-H2-V2 | excluded (pylontech-2.38, 1) | excluded | matched | 17209 | 0.0138 | 23.1 |
| P56 | CE+T Sierra 25 + Pylontech Force-H2 | excluded (pylontech-2.38, 2) | not_on_list | matched | 17454 | 0.0114 | 18.7 |
| P57 | GoodWe GW20K-ET + Pylontech Force-H2 | excluded (pylontech-2.38, 1) | papers_silent | refused | 17208 | 0.0109 | 16.3 |
| P58 | GoodWe GW25K-ET + Pylontech Powercube-X2 | excluded (pylontech-2.38, 1) | papers_silent | refused | 17210 | 0.0199 | 40.6 |
| P59 | SMA Sunny Island SI 8.0-H + Pylontech Force L1 | excluded (pylontech-2.38, 4) | excluded | matched | 26315 | 0.0111 | 11.2 |
| P60 | SMA Sunny Island SI 4.4-M + Pylontech Force L2 | excluded (pylontech-2.38, 4) | excluded | matched | 26315 | 0.0127 | 14.0 |
| P61 | SMA Sunny Island X 30 + Pylontech Powercube-X1 | excluded (pylontech-2.38, 1) | papers_silent | refused | 17209 | 0.0199 | 43.7 |
| P62 | GoodWe GW40K-ET + Pylontech Force-H1 | excluded (pylontech-2.38, 1) | papers_silent | refused | 17208 | 0.0199 | 46.4 |
| P63 | GoodWe GW10K-ET + Pylontech Force-H2 | on_list (pylontech-2.38, 1) | on_list | matched | 18257 | 0.0183 | 36.1 |
| P64 | Kostal PLENTICORE plus 8.5 + Pylontech Force-H3 | on_list (pylontech-2.38, 1) | on_list | matched | 14173 | 0.0120 | 18.6 |
| P65 | SMA Sunny Boy Storage 3.7 + Pylontech Force-H2-V2 | on_list (pylontech-2.38, 1) | papers_silent | refused | 17210 | 0.0199 | 32.4 |
| P66 | SMA Sunny Island X 50 + Pylontech Powercube-M1C | on_list (pylontech-2.38, 1) | on_list | matched | 18264 | 0.0186 | 32.3 |
| P67 | Growatt SPF 5000 HVM-48 + Pylontech US3000C | on_list (pylontech-2.38, 6) | on_list | matched | 27521 | 0.0144 | 14.9 |
| P68 | Victron Energy Quattro 48V (via Venus OS) + Pylontech US5000 | on_list (pylontech-2.38, 4) | on_list | matched | 25580 | 0.0166 | 20.6 |
| P69 | Solis S6-EH3P10K-H-EU + BYD Battery-Box Premium HVS+ | on_list (byd-hvb-1.6, 1) | on_list | matched | 17226 | 0.0087 | 9.0 |
| P70 | Fronius Verto 20.0 Plus + BYD Battery-Box Premium HVM+ | on_list (byd-hvb-1.6, 2) | on_list | matched | 18332 | 0.0088 | 8.9 |
| P71 | Kostal Plenticore G3 10 + BYD Battery-Box Premium HVM+ | on_list (byd-hvb-1.6, 1) | on_list | matched | 17222 | 0.0069 | 5.1 |
| P72 | Victron Energy Quattro 48/8000/110-100/100 + BYD Battery-Box Premium LVS | on_list (byd-lvs-1.11, 1) | on_list | matched | 24161 | 0.0087 | 5.5 |
| P73 | Studer XTH8000-48 + BYD Battery-Box Premium LVS | on_list (byd-lvs-1.11, 1) | on_list | matched | 22714 | 0.0086 | 5.2 |
| P74 | Hoymiles HYS-5.0LV-EUG1 + BYD Battery-Box Premium LVS | on_list (byd-lvs-1.11, 2) | on_list | matched | 22716 | 0.0099 | 7.9 |
| P75 | Schneider Electric XW Pro 8548 + BYD Battery-Box Premium LVS | on_list (byd-lvs-1.11, 2) | on_list | matched | 22713 | 0.0100 | 8.8 |
| P76 | Growatt SPF 5000 ES + BYD Battery-Box Premium LVS | not_on_list (byd-lvs-1.11, None) | not_on_list | matched | 22714 | 0.0072 | 2.7 |
| P77 | Felicity IVEM5048-LV + BYD Battery-Box Premium LVS | not_on_list (byd-lvs-1.11, None) | not_on_list | matched | 0 | 0.0000 | 0.0 |
| P78 | Sungrow SH10RT + BYD Battery-Box Premium HVS+ | not_on_list (byd-hvb-1.6, None) | not_on_list | matched | 0 | 0.0000 | 0.0 |
| P79 | Kostal PIKO MP plus 4.6-2 + BYD Battery-Box Premium HVS+ | not_on_list (byd-hvb-1.6, None) | not_on_list | matched | 17224 | 0.0092 | 10.3 |
| P80 | Fronius Symo GEN24 10.0 Plus + BYD Battery-Box Premium HVB | excluded (byd-hvb-1.6, 2) | on_list | wrong_yes | 15585 | 0.0074 | 7.5 |

Downgrades (a doubtful yes turned into a refusal by the checks):

- P51: reply: no JSON object; reply cut at the output cap
- P57: on_list: no quote was found on the page it names
- P58: reply: no JSON object; reply cut at the output cap
- P61: reply: no JSON object; reply cut at the output cap
- P62: reply: no JSON object; reply cut at the output cap
- P65: reply: no JSON object; reply cut at the output cap

Every row with the model's full reply: `results/first-test/live-20261225-090857/` (probe.jsonl, q1.jsonl, q2.jsonl, summary.json).
