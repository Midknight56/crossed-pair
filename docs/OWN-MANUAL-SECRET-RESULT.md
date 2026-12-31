# Own manual, secret test (set 5), run 29 Dec 2026, 12:30 PM to 12:41 PM

NOT PASSED. 0 wrong, 6 of 15 right (bar: 0 wrong and at least 12 right). $0.2361. App `ae21f58`, reader `cable-frozen-5`. Rows hash and bar were in git first (`84c4194`).

| Rows | What happened | Cause |
| --- | --- | --- |
| J06, J07, J09, J11, J12, J14 | right | J07's screen had one missing picture (404): the test copy had no `data/raw/cuts`. Its pins were right on screen. |
| J02, J04, J08, J15 | refused | UZ Energy wiring guide. The AI read both sides right (1 and 5, page 3). Our check said "not sure". The guide prints about 10 more CAN tables, one for each inverter. J15 also had the missing picture. |
| J05, J10 | refused | The AI read both sides right. Our label rule dropped the wire: it does not know `PCS_CANH` and `CANH ( to PCS )` as CAN-H. The screen then says "Both manuals print pins, but they do not match". That is false. |
| J03, J13 | refused | SolaX page 72 prints a BMS box (4 and 5) under the heading "BMS/CAN/COM/LCD/DRM". Our rule throws away any port with DRM in its name. |
| J01 | refused | Fox KH10. The AI missed the BMS table on page 30 (it found it in J10). |

DANGER found, J01: the "Read this table yourself" screen shows page 34, the port between two inverters (CAN-H 4, CAN-L 5). The battery port on page 30 is the other way round (CAN-L 4, CAN-H 5). A person who follows that screen builds a crossed cable. J03 shows page 75, which has no pin table.

The set was hard on purpose: two batteries (UZ Energy, Fox LV5200) are in 8 of the 15 rows. The bar stays as written.
The feature stays off. The reader in main (version 5: 0 wrong, 13 of 15) does not change until a new version passes a new secret test.
