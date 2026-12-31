# Crossed Pair: result of the fourth secret cable test (version 5)

Run once on 28 Dec 2026, 10:07 to 10:12 PM, from the tag `cable-frozen-5` (`778781c`) in a clean copy. 15 cables, 26 calls, $0.1969 of the free credit. The bar was written before: `docs/BAR-CABLE-SEALED-4.md`.

| Mark | Needed | Result | Holds |
| --- | --- | --- | --- |
| 1 Wrong wires | 0 | **0 of 15** | yes |
| 2 Right answers | at least 13 of 15 | **13 of 15** (papers as printed 9 of 11, pictures 4 of 4) | yes |

**PASSED, with nothing to spare.** I read the port of every right answer: all come from the battery port, none from another port. Cables may be shown. The 15 rows are spent and are practice rows now.

## The 2 refused rows

| Row | What happened |
| --- | --- |
| H04 (SRNE with Epcom) | **The AI misread the battery table:** CAN-L on pins 1 to 6 in place of pin 8. The paper prints NC for pins 1 to 6. The paper's own text gave 7 and 8, so the app refused. In H01 and H07 the AI read the same page right. So the AI does make mistakes. Here the second reader stopped it. It must never be switched off |
| H08 (Hoymiles USG1 with Amensolar) | The AI was right (4, 5). No second reader could read the pin list beside the plug drawing, so the app refused |

## Which second reader confirmed each drawn cable

Counted from the two run files (`results/cable-test/live-rows-20261228-220702.jsonl` and `live-rows-20261228-221149.jsonl`, field `out.witness`; not in the public copy). Of the 12 drawn cables, 8 were confirmed at both ends by the PDF's text layer or Windows' text scanner: H01, H03, H05, H07, H10, H11, H14, H15. 4 needed the model's second look at one or both ends: H02 (inverter end), H06 (inverter end), H12 (both ends), H13 (inverter end). All 12 were right.

## What this does not prove

- 12 answers drew a cable and all 12 were right. The 13th right answer has no drawing: for that cable a paper prints wire colours but no signal names, so the right answer was "the papers do not say". The key was written before the run.
- That is a small number. With 0 wrong of 12 the true share of wrong cables can still be as high as about 22% (95% limit), so the film and the page may say "0 wrong of 15 secret cables", and never more than that.
- The answer must keep showing the makers' own pages beside the cable, with the words that the user must check them.

| Version | Secret test | Wrong | Right |
| --- | --- | --- | --- |
| 1 | 13 cables | 2 | 9 |
| 3 | 15 cables | 0 | 10 |
| 4 | 15 cables | 0 | 6 (8 by the frozen scoring) |
| **5** | **15 cables** | **0** | **13** |
