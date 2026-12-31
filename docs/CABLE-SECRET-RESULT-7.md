# Secret test 7, reader version 7: NOT PASSED (29 Dec 2026, 6:40 PM)

Bar: `docs/BAR-CABLE-SEALED-7.md`, in git before the run (`eba3228`). HELD way, 15 rows, one run, no row run twice. Cost $0.1382.

| Way | Wrong | Right | Refused | Bar | Passed |
| --- | --- | --- | --- | --- | --- |
| HELD | 0 | 11 | 4 | 0 wrong, 13 right | no |
| OWN | not run | | | 0 wrong, 12 right | dropped |

OWN was not run: HELD had already failed, version 7 cannot go into main, so the money would decide nothing.

| Refused | Why |
| --- | --- |
| Q05, Q12 (Growatt MIN-XH) | The paper names the pins BAT_A and BAT_B and says "RS485A or CANH" only in the next column. The code's label rule stopped the cable |
| Q06, Q14 (BSL) | The battery paper is a Victron cable table ("Battery side: Pin 4"). The AI read it right, the second check did not confirm it |

In all 4 the AI's own pins were the right ones. The code said no. That is the safe side, but it is under the bar.

## What follows (the rule written before the run)

- Main keeps reader version 5 (secret test 4: 0 wrong, 13 of 15).
- "Add your own manual" is dropped for this contest. `OWN_MANUAL` stays off.
- No more reader rounds for this contest.
- The result of version 5 is "0 wrong of 15 secret cables, 13 drawn, 2 refused".
