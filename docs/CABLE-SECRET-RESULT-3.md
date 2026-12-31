# Crossed Pair: result of the secret cable test (version 3)

Run once on 25 Dec 2026, 4:28 to 4:33 PM, from the tag `cable-frozen-3` (`312d726`) in a clean copy. 15 cables, 15 calls, $0.1713 of the free credit. The bar was written before: `docs/BAR-CABLE-SEALED-2.md`.

| Mark | Needed | Result | Holds |
| --- | --- | --- | --- |
| 1 Wrong wires | 0 | **0 of 15** | yes |
| 2 Right answers | at least 13 of 15 | **10 of 15** (papers as printed 9 of 11, pictures 1 of 4) | **no** |

**The rule holds:** one mark fails, so no cable is shown to anyone. A next version needs new secret rows. These 15 rows are spent and are practice rows now.

For comparison, the first run of version 1: 9 right, 2 refused, 2 WRONG of 13.

## The five refusals, looked at one by one

| Row | What the app said | Why | Was the refusal good? |
| --- | --- | --- | --- |
| F02 Victron GX with BlueNova (7 to 7, 8 to 8) | the papers do not say | the model's own note has the right pins for both sides, but its answer field says "silent" | no: our loss |
| F10 Phocos with Deka (6 to 1, 7 to 2) | not sure | the model read the Deka picture one cell off (2, 3). The free text reader found 1, 2. They differ, so no cable | **yes: this would have been a wrong cable** |
| F12 GoodWe with BlueNova, pictures (4 to 7, 5 to 8) | not sure | the model was right. The free text reader misread one digit (4, 3) | no: our loss |
| F13 Victron GX with Dyness, picture (7 to 4, 8 to 5) | the papers do not say | the model did not accept a table with 16 pins as the pin table | no: our loss |
| F14 Sofar with UZ Energy, pictures (1 to 1, 2 to 5) | the papers do not say | the same: a 16 pin plug, "not an RJ45 table". With the printed paper (F06) it was right | no: our loss |

Free check before the run: all 15 rows send the page that prints the pins (version 2 missed 3).
