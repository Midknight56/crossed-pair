# Which end is pin 1: the plug pictures of the held manuals

Checked by eye on 30 Dec 2026 at 150 dpi (pages rendered from the held PDFs in `data/raw/manuals/`).
The answer screen says at its drawing: "Pin 1: hold each plug with its clip away from you and its cable down.
Pin 1 is on the left." ICC's help page says the same: "first pin on the left with the clip pointed away from you"
(https://icc.com/help/position-1-located-rj-45-modular-plug-jack/).

A socket seen from the front with its clip slot down has pin 1 on the left; turned upside down (slot up) it reads
8 to 1 from the left. Both are the same socket. A manual whose picture numbers the plug another way is marked
"other way" here and in `engine/present.py` (PIN_ONE_OTHER_WAY): its answers get no such line. None does today.

| Manual | PDF page | What the picture shows | Result |
| --- | --- | --- | --- |
| `deye-se-g10.2` | 21 | socket, slot down, 12 34 5678 from the left (PCS and IN ports) | same |
| `deye-se-g5.1-pro-b` | 10 | socket, slot down, 12 34 5678 from the left (PCS, IN, OUT) | same |
| `deye-sun-3-6k-sg04lp1-eu-2024` | 53 | socket, slot down, 1 to 8 from the left; plug side view 8 to 1 from the tip | same |
| `pylontech-us3000c-ul` | 19 | socket, slot down, 1 to 8 from the left; plug, contacts up, 1 to 8 | same |
| `felicity-ivem-lv` | 16, 17 | no numbered plug picture (wiring scene only) | no picture |
| `felicity-ivem6048-ii-fr` | 19 | socket, slot down, 12345678 from the left; plug side view 8 to 1 | same |
| `victron-ve-can-bms-cable` | text | held as text, no picture | no picture |
| `victron-gx-manual` | 94 | pin table only | no picture |
| `byd-lvs-bmu-1.2` | 2 | plug, contacts facing, cable down, 1 to 8 from the left | same |
| `pytes-48100r-te-plus` | 14 | socket, slot down, 12345678 from the left | same |
| `pytes-e-box-48100r-v1.4` | 20 | socket, slot down, 12345678 from the left | same |
| `weco-5k3-xp` | 23 | socket, slot up, 8 to 1 from the left (the same socket upside down) | same |
| `growatt-spf-3500-5000-es` | 8 | socket, slot up, 87654321 from the left (the same socket upside down) | same |
| `deka-dd5300` | 25 | socket, slot up, 8 to 1 from the left (the same socket upside down) | same |
| `solis-s6-eh2p-lv` | 51 | plug side view, pins 1 to 8 with the T568B colours (pin 1 white and orange) | same |
| `discover-helios` | 39 | socket, slot down, 1 to 8 from the left | same |
| `solark-12k-2p-n` | 15 | socket, slot down, 1 to 8 from the left, T568B colours | same |
| `renon-xcellent-plus` | 38, 39 | socket, slot up, 87654321 from the left; plug, contacts up, 12345678 | same |
| `sma-sunny-island-6.0h` | none | no pin page held | no picture |
| `uz-l051100-a` | 12 | socket, slot down, 1 to 8 from the left | same |
| `luxpower-sna-3-6k` | 15 | small port drawings with no numbers; pin table only | no picture |
| `homegrid-stackd` | none | no pin page held | no picture |

"No picture" is not "other way": the manual prints no plug picture to compare, so its pin table counts by the
standard plug, the same as every picture above.
