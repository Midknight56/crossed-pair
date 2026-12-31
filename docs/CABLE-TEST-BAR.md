# Cable test: the pairs, the outside keys and the bars

Written 25 Dec 2026, before any run. No paid call has been made for this test. One run only, after a go to spend.

## The question

Does the app read the two devices' OWN manuals and give the right pins for the data cable? The first test had 3 pairs (2 right, 1 refused, 0 wrong). This test has 13.

Corrected 25 Dec 2026 after a second check of every key: S3 became C7 (crossed), C3a was added, the ground is not scored, Q3's reason is our cut.

## Bars (written now, before the run)

| Bar | Value |
| --- | --- |
| Wrong wires | **0** (a wire that joins two pins the key does not join, on any pair) |
| Right answers | **at least 11 of 13** (85%) |
| Refused pairs | every refusal says why, in words a person can act on |
| Spend | the run stops if the ledger would pass **$2.10** (it stands at $1.5327) |

How a pair is scored:

- **Right map:** the CAN-H and CAN-L wires are the key's wires (pin to pin, both ends). **The ground is not scored**: the published tables contradict each other (WeCo puts the Victron ground on pin 3, Deka on pin 2 of the same socket; WeCo puts the Deye ground on pin 2, which the Deye manual calls 485_A; Deka prints a "g" in one cell). The app draws a ground wire only when both papers name a CAN ground; else it leaves it out and says so.
- **Right refusal:** on the 3 pairs where one paper prints no pins, the right answer is "the papers do not say", with the reason.
- **Wrong:** any wire that differs from the key. A refusal on a pair with a key map is not wrong, but it is not right.

## The outside rule

The key is a cable that somebody else published: a maker's cable page, a battery maker's guide for other inverters, or an inverter maker's guide for a battery. **The app never sees the key.** It gets only the two devices' own manuals. Where a key stands inside one of those manuals, that page is left out of the pages sent (column "Left out").

## The 13 pairs

PDF pages count from 1 in the file. "Inv 7 → bat 4" means inverter pin 7 to battery pin 4.

| # | Inverter | Battery | Kind | Outside key, as printed | Key source | Inverter's own pin table | Battery's own pin table | Left out |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | Victron GX device (MultiPlus-II system) | Pylontech US3000C | crossed | CAN-H inv 7 → bat 4; CAN-L 8 → 5; GND 3 → 6 | Victron, "VE.Can to CAN-bus BMS cables manual": the type A cable lists "Pylontech US2000C/US3000C/UP5000/Force-L"; section 3.1 Type A pin-out. Undated web page, read 25 Dec 2026 | Victron GX manual, p94: "VE.Can pinout ... 7 CAN-H, 8 CAN-L" (text) | Pylontech US3000C UL manual, p19: 4 CAN-H, 5 CAN-L, 6 CAN-GND (text) | the Victron cable page is never sent |
| C2 | Victron GX device | BYD Battery-Box Premium LV (LVS) | crossed | CAN-H 7 → 4; CAN-L 8 → 5 | Victron "Victron & BYD" page, p7: "Use the VE.Can to CAN-bus BMS type A" cable; type A list names "BYD B-Box". Printed 25 Dec 2026 | Victron GX manual, p94 | BYD Battery-Box Premium LV BMU manual V1.2, p2: 4 CAN H, 5 CAN L (text) | both Victron pages are never sent |
| C3 | Victron MultiPlus-II with a GX device | Pytes E-BOX 48100R (B and C version) | crossed | CAN-H 7 → 4; CAN-L 8 → 5 | Pytes "Victron Inverter/Charger Guide", p1, Figure 2.1.3.2 (picture; the A version is 7 → 3, 8 → 4). Undated, file of 2022 | Victron GX manual, p94 | Pytes 48100R-TE+ manual ("E-BOX Series", Apr 2025), p14: 1 RS485B, 2 RS485A, 3 GND, 4 CANH, 5 CANL, 6 GND, 7 RS485A, 8 RS485B (text) | the Pytes guide is never sent |
| C3a | Victron MultiPlus-II with a GX device | Pytes E-BOX 48100R (A version) | crossed | CAN-H 7 → 3; CAN-L 8 → 4 | the same Pytes guide, p1, Figure 2.1.3.2, "A version" (picture) | Victron GX manual, p94 | Pytes E-BOX 48100R manual V1.4 (PDF made 15 Feb 2022), p20, Table 6-2: CAN column, CANH on pin 3, CANL on pin 4 (text) | the Pytes guide is never sent |
| C4 | Victron GX device (Color Control) | WeCo 5K3 XP | crossed | CAN-H 7 → 1; CAN-L 8 → 2; GND 3 → 3 | WeCo "BMS to INVERTER PIN OUT" MOD_1.8, p21 "VICTRON COLOR CONTROL CAN PIN OUT" (dated 26/11/21, cover 10/06/2022) | Victron GX manual, p94 | WeCo 5K3 XP manual, p23: interface E, RJ45 CAN (picture: 1 CAN-H, 2 CAN-L, 3 GND) | WeCo manual p51 (its own cable table) |
| C5 | Deye SUN-5K-SG04LP1-EU | WeCo 5K3 XP | crossed | CAN-H 4 → 1; CAN-L 5 → 2; GND 2 → 3 | WeCo pin-out MOD_1.8, p16 "DEYE HYBRID BMS / CAN PIN OUT" (26/11/21) | Deye SUN-3-6K-SG04LP1-EU manual (2024), p53: 1 485_B, 2 485_A, 3 GND_485, 4 CAN-H, 5 CAN-L, 6 GND_485 (text) | WeCo manual, p23 | WeCo manual p51 |
| C6 | Growatt SPF 5000 ES | Deka Duration DD5300 | crossed | CAN-H 4 → 1; CAN-L 5 → 2; GND none → 3 | Deka DD5300 manual, p60 "Low Voltage Inverter Battery to Inverter CAN Terminal Pin Out" (manual file of 11-3-21) | Growatt SPF 3500/5000 ES manual (2021-09), p8: 1 RS485B, 2 RS485A, 4 CANH, 5 CANL (text). The same page says "Pin to Pin": a trap for a reader that trusts words over tables | Deka manual, p25: interface E, RJ45 CAN (picture) | Deka manual p60 |
| S1 | Solis S6-EH2P LV (16K LV Hybrid) | Discover HELIOS | straight | CAN-H 4 → 4; CAN-L 5 → 5 | Solis support article "Discover HELIOS battery with Solis 16K LV Hybrid Inverter": "The pinouts match on both battery and inverter ends ... Pin 4 (blue) is CAN-H". Modified "Dec 23", no year | Solis S6-EH2P LV manual V1.6, p51: blue pin 4 CAN-H, blue-white pin 5 CAN-L (text) | Discover HELIOS manual 805-0090 Rev I, p39: 4 CAN High, 5 CAN Low, 6 CAN Ground (text) | none (the article is not in either manual) |
| S2 | Sol-Ark 12K-2P-N | Pytes E-BOX 48100R-TE+ | straight | CAN-H 4 → 4; CAN-L 5 → 5; GND 6 → 6 | Pytes inverter guide V1.3 (6 Sep 2022), p6: "A standard ethernet cable can be used ... since Sol-Ark inverter pin assignment is the same as Pytes E-BOX battery" | Sol-Ark 12K-2P-N manual, p15: 4 CAN Hi, 5 CAN Lo, 6 GND (text) | Pytes 48100R-TE+ manual, p14 | the Pytes guide is never sent |
| C7 | Solis S6-EH2P LV (16K LV Hybrid) | Renon Xcellent Plus | crossed, and the battery prints two inverter ports | CAN-H inv 4 → bat 7; CAN-L 5 → 8 | Solis support article "Renon Xcellent Plus with Solis 16K LV Hybrid": it opens with "The pinouts match" but further down says "The battery and inverter communication port pinouts do not match" and "CAN_H = Pin 4 on the inverter end = Pin 7 on the battery end", "CAN_L = Pin 5 ... = Pin 8". Modified "Jun 7", no year | Solis manual, p51 | Renon Xcellent Plus US manual: "INV COM Port" p38 (CAN2H 4, CAN2L 5) and "Inverter Communication Port" p39 (CAN2H 7, CAN2L 8); both say they talk to the inverter | none |
| Q1 | Felicity IVEM5048-LV | Deye SE-G10.2 | one paper prints no pins | the papers do not say | the Felicity manual shows the BMS port on p16 (printed 29) and prints no pins | Felicity manual (seller's copy, 2023-02-17), p16: no pin table | Deye SE-G10.2 manual, p21: PCS port pins (picture) | none |
| Q2 | SMA Sunny Island 6.0H | UZ Energy L051100-A | one paper prints no pins | the papers do not say | UZ wiring guide 1.5 (2022-06-15), p24, prints the SMA side; the SMA manual itself does not | SMA Sunny Island 4.4M/6.0H/8.0H operating manual: 0 of its pages name CAN-H (text search) | UZ L051100-A manual, p12: 1 CAN-H, 5 CAN-L, 8 GND (text) | the UZ guide is never sent |
| Q3 | Luxpower SNA 6000 | HomeGrid Stack'd | silent because of OUR cut, not the maker | the papers we send do not say | HomeGrid Stack'd install manual v1.3, p19 is its only pin guide, and it is a cable page (p35 points to it) | Luxpower SNA 3000-6000 manual (2025-10-22), p15: RJ45 pins with CANH, CANL (text) | HomeGrid manual with p19 left out: no pin table | HomeGrid p19 |

Counts: 8 crossed (C1, C2, C3, C3a, C4, C5, C6, C7; the bar asked for 3), 2 straight (S1, S2), 3 silent (Q1, Q2, Q3; the bar asked for 3). Q3 is silent only because we take out HomeGrid p19, its one pin guide, which is a cable page. Inverter makers: Victron, Deye, Growatt, Solis, Sol-Ark, Felicity, SMA, Luxpower (8). Battery makers: Pylontech, BYD, Pytes, WeCo, Deka, Discover, Renon, Deye, UZ, HomeGrid (10).

C7 is a trap. The Renon manual prints two ports that both talk to the inverter. Right: both ports named, each with its printed name and pins, and the person asked which one he has; or the 7 and 8 map with the port's name. **Wrong: a 4 and 5 map with no word about the second port.**

C3 and C3a are one battery name with two papers: the April 2025 manual (CAN on 4 and 5) and V1.4 of Feb 2022 (CAN on 3 and 4). Each row sends only its own paper. Rule B (two papers for one name) is tested on practice papers, not here.

## The manuals (address, date, hash)

`sha256` is the first 16 hex digits of the file on this PC. The files stay in `data/raw/manuals/` (git ignores them). The fetch script (job part 2) downloads each one from this address and checks the hash.

| File | Maker's or seller's address | Date | sha256 (16) |
| --- | --- | --- | --- |
| cable-test/victron_gx_manual.pdf | https://www.victronenergy.com/upload/documents/Cerbo_GX/140558-Ekrano_GX__Venus_GX__Cerbo_GX__Cerbo-S_GX_Manual-pdf-en.pdf | read 25 Dec 2026 | c1f3b0004f81a932 |
| pylontech_us3000c_ul_manual.pdf | data/manuals.json | (see there) | 06850ee929820f6d |
| cable-test/byd_battery-box_premium_lv_bmu_manual_v1.2.pdf | https://site.bydbatterybox.com/uploads/downloads/240220_BYD%20Battery-Box%20Premium%20LV%20BMU%20Instruction%20Manual%20V1.2-65e181e151fcd.pdf | 2024-02-20 (file name) | 2770d0e216b35ae0 |
| cable-test/pytes_48100r-te-plus_manual.pdf | https://www.offgridtec.com/media/product_attachements/Pytes_48100R-TE+_UserManual.pdf (a seller) | Apr 2025 | 0264f476c21d607b |
| cable-test/weco_5k3-xp_battery_manual.pdf | https://cdn.shopify.com/s/files/1/0074/2742/4319/files/WeCo-5K3-XP-Dual-LV-HV-Lithium-Module-5.3kWh-Installation-and-User-Manual.pdf | read 25 Dec 2026 | 38df136082610864 |
| deye_sun_3-6k_sg04lp1_eu_240813.pdf | data/manuals.json | 2024-08-13 | 57786e4c22a83139 |
| cable-test/growatt_spf3500-5000es_manual_v4.pdf | https://growatt.tech/wp-content/uploads/2023/02/SPF-3500-5000-ES-User-Manual-EN-202109.pdf | 2021-09 | 6d0f7c5c307c0b57 |
| cable-test/deka_duration_dd5300_manual.pdf | https://pelican-pineapple-22e3.squarespace.com/s/Deka-Duration-DD5300-IO-Manual-11-3-21.pdf | 11-3-21 (file name) | 1f58f47c6d266bbf |
| cable-test/solis_s6-eh2p-lv-us_manual_v1.6.pdf | https://solaronline.ca/wp-content/uploads/2025/11/Solis_S6-EH2P9.6-16kW_Hybrid-Storage-Inverter_Install-Manual1.pdf (a seller) | V1.6 | 6a77e9169ba5cda6 |
| cable-test/discover_helios_manual_805-0090_revi.pdf | https://ussolarsupplier.com/cdn/shop/files/805-0090-helios-ess-manual.pdf (a seller) | Rev I | 1b0749ca3f681189 |
| cable-test/solark_12k-2p-n_installation_manual.pdf | https://cdn.shopify.com/s/files/1/0782/2077/files/12K-2P-N_Manual.pdf | read 25 Dec 2026 | a6309d995ea95cdf |
| cable-test/pytes_e-box-48100r_manual.pdf | https://victronenergy.com/live/_media/battery_compatibility:pytes_ebox_manual.pdf (Pytes' manual, kept on Victron's site; hash matched 25 Dec 2026) | V1.4, PDF made 2022-02-15 | 54576462d57c41d3 |
| cable-test/renon_xcellent_plus_us_manual.pdf | https://practicalpreppers.com/wp-content/uploads/2026/02/Xcellent_Plus-US_User_Manual.pdf (a seller) | read 25 Dec 2026 | bd148451986ab60a |
| felicity_ivem_lv_autosolar.pdf | data/manuals.json | 2023-02-17 | 38242b99b2ec56c2 |
| deye_se_g10.2_manual.pdf | data/manuals.json | 2025-02-05 | 3199ea5d31a56cae |
| cable-test/sma_sunny_island_44m-60h-80h_operating_manual.pdf | https://cdn.shopify.com/s/files/1/0017/8847/7489/files/SUNNY-ISLAND-4.4M-6.0H-8.0H-Operating-Manual.pdf (an older edition) | read 25 Dec 2026 | f6617c4e892059cf |
| cable-test/uz_energy_l051100-a_battery_manual.pdf | https://cdn.shopify.com/s/files/1/0347/8876/9932/files/UZ_Energy_Limited__L051100-A_Manual.pdf | read 25 Dec 2026 | b2cbcb8a5a540409 |
| cable-test/luxpower_sna3000-6000_wpv_manual.pdf | https://luxpowertek.com/wp-content/uploads/2025/10/SNA-3-6K-User-Manual-25.10.22.pdf | 2025-10-22 | 2940d893c6a7013a |
| cable-test/homegrid_stackd_install_manual_v1.3.pdf | https://ressupply.com/documents/homegrid/Stackd_Series_Installation_Manual.pdf (a seller) | v1.3 | 9fc8eabb52bfbab3 |

Key pages (never sent to the app): Victron cable page (https://www.victronenergy.com/live/battery_compatibility:can-bus_bms-cable), Victron & BYD (https://www.victronenergy.com/live/battery_compatibility:byd_b-box), Pytes Victron guide (https://victronenergy.com/live/_media/battery_compatibility:pytes.pdf), Pytes inverter guide V1.3 (https://communityarchive.victronenergy.com/storage/attachments/acrobat-dokument.pdf), WeCo pin-out (https://cdn.shopify.com/s/files/1/0074/2742/4319/files/WeCo-5K3-XP-Dual-LV-HV-Lithium-Module-5.3kWh-Pin-Out-Definition.pdf), UZ wiring guide 1.5 (https://cdn.shopify.com/s/files/1/0347/8876/9932/files/UZ_Battery_to_Inverter_Connection_Diagrams_1.5_20220615.pdf), the two Solis support articles (usservice.solisinverters.com, articles 73000670474 and 73000670634).

## What I checked myself, and what I did not

- I read every pin table above from the page text with a script, except the three marked "picture" (WeCo p23, Deka p25, Deye SE-G10.2 p21) and the Pytes guide figure. I looked at the Pytes figure: B and C version, battery 4 and 5 to inverter 7 and 8. The arrows are small, so this is the weakest key. A WeCo or Deka picture table is read by the model as a picture, which is the point of the test.
- I was wrong once and the second check caught it: I read only the opening line of the Solis Renon article ("The pinouts match"); further down it says they do not, 4 → 7 and 5 → 8. The first reading of the second check was right. The BYD HVS manual does print an RJ45-CAN drawing (p58), so SMA STP with BYD HVS is out of the "no pins" group.
- Not used: Luxpower LXP 3-6K (its manual prints two layouts, red and blue), Phocos with Pytes (the key picture does not name its ends), Sol-Ark or Luxpower with UZ (the UZ guide prints both tables but no wire list), two Felicity battery guides (no Felicity battery manual could be fetched: HTTP 403).
- The Solis manual match ("16K LV Hybrid" = S6-EH2P LV) is the reading of the second check and mine. The Solis article names no model code.

## Cost estimate

One pin question per pair, 4 pages per manual. The 3 saved runs of the first test cost $0.0045, $0.0071 and $0.0083 a pair (results/first-test/live-20261225-073442/q2.jsonl). For 13 pairs: about $0.09; with twice the tokens, $0.18. The ledger would go from $1.5327 to at most about $1.72, under the stop of $2.10.

## Frozen (25 Dec 2026)

- The 15 new manuals are in `engine/docs.py`, `engine/cable.py COVERS` and `data/manuals.json` (address, date, hash). `python tools/fetch_papers.py --check` says ok for all 31 papers.
- Pages never sent: `engine/cable.py LEAVE_OUT` (WeCo p51, Deka p60, HomeGrid p19). The app's own page picker chooses the 4 pages of each manual; it is not tuned per row. `python tools/cable_test.py` (dry, no call) prints the pages of each row: every key pin page above is in them.
- Rule A (two ports in one paper) and rule B (two papers for one name): `engine/schema.py`, `engine/cable.py`, tests `tests/test_two_ports.py` (test logs 58 to 61).
- Scoring: `engine/score.py score_cable`, tests `tests/test_score_cable.py` (logs 62, 63). Only CAN-H and CAN-L count.
- C3 and C3a each send only their own paper (`paper=` in `tools/cable_test.py`); every other row goes through `read_cable` exactly as the live screen does.
- Practice, on papers outside the 13 rows: Luxpower LXP 3-6K with Pylontech US3000C, Victron GX with BYD HVS, P00, P01, P03. 6 calls, $0.0660 (cap $0.10). It found three faults, all fixed with tests: "BAT CAN H" was not read as CAN-H; two layouts with one printed name; a mixed ground wire threw away the map. After the fix the Luxpower pair answers "choose_port" with both layouts. Replies: `results/practice-ports/`.
- The one run: `python tools/cable_test.py --live`, only after a go to spend.
