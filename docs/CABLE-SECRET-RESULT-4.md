# Crossed Pair: result of the third secret cable test (version 4)

Run once on 28 Dec 2026, 8:56 to 9:02 PM, from the tag `cable-frozen-4` (`7eb1b89`) in a clean copy. 15 cables, 26 calls, $0.2141 of the free credit. The bar was written before: `docs/BAR-CABLE-SEALED-3.md`.

| Mark | Needed | Result | Holds |
| --- | --- | --- | --- |
| 1 Wrong wires | 0 | **0 of 15** | yes |
| 2 Right answers | at least 13 of 15 | **6 of 15** by the bar; 8 of 15 by the frozen scoring | **no** |

G07 and G13 (SolaX) were scored right, but the pins came from the PARALLEL_1 port, not from the battery port. By the rule written before the run they count as not right.

**The rule holds:** no cable is shown to anyone. The 15 rows are spent and are practice rows now.

## What went wrong, looked at one by one

In all 13 answers that name pins for both sides, the AI read the pins of the port it named **right**. The losses come from our own code around it.

| Rows | What happened | Cause |
| --- | --- | --- |
| G01, G02, G12 (Fox ESS) | AI: 5, 4 (right). Second reader: 8, 4 | the pin table lies on its side (pins in the top row). Our reader looks along rows only. The text layer has a special hyphen, so our code did not use it |
| G03, G04 (Sofar HYD-ES) | AI: 1, 2 (right). Second reader: nothing | the paper prints "CANH---pin1", not a table |
| G10 (Fox ESS with Skanbatt) | "the papers do not say", though both ports with their pins are in its own answer | the answer field goes against its own pins |
| G14 (Fox ESS as a picture) | no answer | the AI's reply ran on and on, three times |
| G07, G13 (SolaX) | right by luck | the battery port stands on the next page, which was not sent. The app then took the parallel port. **This can give a wrong wire on another machine. It is the most important fault** |
