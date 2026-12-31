# Secret test 6 (reader version 6), run 29 Dec 2026, written 29 Dec 2026, 4:58 PM

**NOT PASSED, both ways. 0 wrong.** Bar: `docs/BAR-CABLE-SEALED-6.md` (`3f4e1e5`). Tag `cable-frozen-6`. $0.3152 (held $0.1319, own $0.1833).

| Way | Right | Refused | Wrong | Not finished |
| --- | --- | --- | --- | --- |
| HELD | 3 (K01, K03, K04) | 4 (K02, K05, K07, K08) | 0 | 8 |
| OWN | 3 (K01, K04, K09) | 4 (K02, K05, K07, K14) | 0 | 8 |

The 8 unfinished rows of each way: my own money stop was too low (the app keeps $0.05 free before each call). They could run again, but 4 refused rows already make 13 (or 12) right impossible. So I stopped, saved the money, and the rows that never gave an answer stay secret.

| Cause | Rows |
| --- | --- |
| One signal on two pins of one port ("4, 8: CANH", "7 & 4: CAN-H"). The AI was right, the check was not sure | K02, K08, K14 |
| Labels "H" and "L" inside a port named CAN are not read as CAN-H and CAN-L. The AI was right in K07 | K05, K07 |
| The AI gave the page number printed on the page (29), not the file's page (39), so the answer was thrown away | K07 held |
| OWN way: the AI wrote "Link type not given" and read the RS485 column | K02 own |
| Screen, K02 own: the picture beside "page 53" shows another part of the page, not the pin table | K02 own |

Decision (the bar's own words): main keeps version 5. "Add your own manual" stays off. One last repair (version 7) and one last secret test. If that fails, the feature is dropped for this contest and the app is entered with version 5.
