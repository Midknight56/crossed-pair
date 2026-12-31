# Crossed Pair

On 13 April 2026 a person wrote on a public solar forum that their controller "does not detect the batteries". The three batteries came from one maker, the controller from another. One person answered that the battery is not supported. Another said that its electronics must be swapped. The next day the person who asked wrote about two other systems of theirs that do work, one of them "by matching the Can H and Can L pins, and setting the dip switches". On 11 September 2026 another person asked: "Can you post a diagram of this fix?" That is the last post. On 30 December 2026 it still had no answer ([the forum thread](https://community.victronenergy.com/t/cerbo-gx-bms-can-2-deye-batteries/56450)). We do not know what caused the first fault. Crossed Pair draws that kind of diagram, from the makers' own manuals.

Many people buy the inverter from one maker and the battery from another. The two boxes must talk over a data cable, so the inverter knows how full the battery is and how much current it may take. The two makers often number the same plug in a different way. On a Victron GX device CAN-H is pin 7. On a Deye SE-G5.1 Pro-B battery it is pin 4. A straight cable then does not work.

Crossed Pair reads the two makers' own papers for you. You type the inverter and the battery. It shows the row from the maker's compatibility list, with every note on it. It draws the data cable pin by pin from the two manuals, and it shows the page of each fact. Where the papers do not say, it says so and stops. It is for people who own a mixed pair and for small installers who fit them.

**Try it:** [crossedpair.pages.dev](https://crossedpair.pages.dev). **Film, 2 minutes:** [youtu.be/AGroEdXshOc](https://youtu.be/AGroEdXshOc).

![The cable for Victron and Deye, drawn by the app: inverter pins 7 and 8 go to battery pins 4 and 5](docs/screens/public/cable-1366.png)

## Judging criteria at a glance

**Technological Implementation.** NVIDIA Nemotron 3.5 Super VL on Nebius Token Factory reads the manual pages as pictures, because many pin tables are pictures with no text under them. Our code checks each pin reading before it draws a wire. The page must exist. The pins must exist in that table. Each wire must join the same signal on both sides ([engine/schema.py](engine/schema.py)). A second reader must find the same pins. First comes the text layer of the PDF. On a page that is a picture, the words come from Windows' own text reader, saved on our computer. Only on a picture page where both give nothing to compare, the model gets one short second question about a large cut of the table, and then it gives the pin numbers itself. If any check fails, the app draws no cable and says why ([engine/witness.py](engine/witness.py), [engine/cable.py](engine/cable.py)). Two doors guard the free credit: judges with a code have their own share, and the public has a small share with a cap for each day ([engine/serve.py](engine/serve.py)). The facts table below gives the numbers.

**Presentation & Documentation.** This README gives the story, the results of the secret tests (also the ones that failed), how to run the app, and its limits. Every number in the facts table is checked against its file by [tools/check_readme.py](tools/check_readme.py). Each answer on the page names the maker's paper and its page. When there is no live answer, the page says why in plain words and offers two saved examples, each marked as saved ([app/paused.js](app/paused.js)).

**Potential Impact.** The problem is real and specific: two makers, two manuals, two pin numbers for one plug. About 675,000 homes in South Africa alone have solar ([Engineering News, 8 Sep 2026](https://www.engineeringnews.co.za/article/fires-at-homes-linked-to-solar-generation-increase-to-25-of-all-cases-fire-ops-sa-2026-09-08)). The app holds 9 maker lists and 22 manuals, and 51 real pairs from those lists ([data/lists.json](data/lists.json), [data/manuals.json](data/manuals.json), [data/pairs.jsonl](data/pairs.jsonl)). It does not replace the makers' manuals. Each answer tells the person to check the pages it shows.

**Quality of the Idea.** The hard part is that the answer is in pictures, not in text, and a wrong cable is worse than no answer. So the model reads, and code decides if the reading may be shown. A refusal always beats a guess. A maker's list is a list of tested pairs: a pair that is not on it is not proved bad, and the app says so. We tested the reader on rows kept secret while we built it, and we kept only the version that passed.

## Facts table

Each value is read from its file by `python tools/check_readme.py`.

| Fact | Value | File |
| --- | --- | --- |
| Secret cables, test 5 | 15 | [docs/CABLE-SECRET-RESULT-5.md](docs/CABLE-SECRET-RESULT-5.md) |
| Wrong wires, secret test 5 | 0 | [docs/CABLE-SECRET-RESULT-5.md](docs/CABLE-SECRET-RESULT-5.md) |
| Right answers, secret test 5 | 13 | [docs/CABLE-SECRET-RESULT-5.md](docs/CABLE-SECRET-RESULT-5.md) |
| Refused, secret test 5 | 2 | [docs/CABLE-SECRET-RESULT-5.md](docs/CABLE-SECRET-RESULT-5.md) |
| Wrong wires, first cable test (version 1) | 2 | [docs/CABLE-TEST-RESULT.md](docs/CABLE-TEST-RESULT.md) |
| Right answers, secret test 6 | 3 | [docs/CABLE-SECRET-RESULT-6.md](docs/CABLE-SECRET-RESULT-6.md) |
| Right answers, secret test 7 | 11 | [docs/CABLE-SECRET-RESULT-7.md](docs/CABLE-SECRET-RESULT-7.md) |
| Right answers, own manual test | 6 | [docs/OWN-MANUAL-SECRET-RESULT.md](docs/OWN-MANUAL-SECRET-RESULT.md) |
| Model | nvidia/Nemotron-3.5-Super-VL | [engine/ask.py](engine/ask.py) |
| Price per 1 million tokens in | $0.30 | [engine/client.py](engine/client.py) |
| Price per 1 million tokens out | $0.90 | [engine/client.py](engine/client.py) |
| Judge share | $4.00 | [engine/serve.py](engine/serve.py) |
| Public share | $2.25 | [engine/serve.py](engine/serve.py) |
| Public cap a day | $0.16 | [engine/serve.py](engine/serve.py) |
| Hard stop | $12.00 | [engine/serve.py](engine/serve.py) |
| Public live days | 2027-03-11 to 2027-03-24 | [host/wrangler.jsonc](host/wrangler.jsonc) |
| Maker lists held | 9 | [data/lists.json](data/lists.json) |
| Manuals held | 22 | [data/manuals.json](data/manuals.json) |
| Real pairs from maker lists | 51 | [data/pairs.jsonl](data/pairs.jsonl) |
| Tests passed | 813 | [docs/test-log/250-all-tests.txt](docs/test-log/250-all-tests.txt) |
| Tests failed | 0 | [docs/test-log/250-all-tests.txt](docs/test-log/250-all-tests.txt) |
| Tests skipped | 1 | [docs/test-log/250-all-tests.txt](docs/test-log/250-all-tests.txt) |
| Tests passed, fresh public copy | 718 | [docs/test-log/247-public-copy-tests.txt](docs/test-log/247-public-copy-tests.txt) |
| Tests skipped, fresh public copy | 20 | [docs/test-log/247-public-copy-tests.txt](docs/test-log/247-public-copy-tests.txt) |
| Tests passed, fresh public copy with no Node.js | 715 | [docs/test-log/248-public-copy-tests-no-node.txt](docs/test-log/248-public-copy-tests-no-node.txt) |
| Tests skipped, fresh public copy with no Node.js | 23 | [docs/test-log/248-public-copy-tests-no-node.txt](docs/test-log/248-public-copy-tests-no-node.txt) |
| Saved wire maps checked | 83 | [docs/test-log/137-wires.txt](docs/test-log/137-wires.txt) |
| Saved wire maps wrong | 0 | [docs/test-log/137-wires.txt](docs/test-log/137-wires.txt) |
| Pin name views checked | 468 | [docs/test-log/138-label-room.txt](docs/test-log/138-label-room.txt) |
| Pin names cut or too close | 0 | [docs/test-log/138-label-room.txt](docs/test-log/138-label-room.txt) |
| Host program size (MiB) | 19.41 | [results/host/size.json](results/host/size.json) |

## The secret tests of the cable reader

Each result file names the bar it ran against, written before the run. The bar file of version 1 is here ([docs/CABLE-TEST-BAR.md](docs/CABLE-TEST-BAR.md)). The later bar files and the git history are not, so a reader cannot check that order here. The rows were kept secret while we built the reader. Each set was run one time. For the passing test you can check the right answers yourself: [docs/CABLE-SECRET-RESULT-5.md](docs/CABLE-SECRET-RESULT-5.md) lists the pins, the page and the maker's paper of all 15 cables. After a run its rows are spent and become practice rows.

| Reader version | Cables | Wrong wires | Right | Passed | Result |
| --- | --- | --- | --- | --- | --- |
| 1 | 13 | 2 | 9 | no | [docs/CABLE-TEST-RESULT.md](docs/CABLE-TEST-RESULT.md) |
| 3 | 15 | 0 | 10 | no | [docs/CABLE-SECRET-RESULT-3.md](docs/CABLE-SECRET-RESULT-3.md) |
| 4 | 15 | 0 | 6 | no | [docs/CABLE-SECRET-RESULT-4.md](docs/CABLE-SECRET-RESULT-4.md) |
| **5** | **15** | **0** | **13, and 2 refused** | **yes** | [docs/CABLE-SECRET-RESULT-5.md](docs/CABLE-SECRET-RESULT-5.md) |
| 6 | 7 of 15 run | 0 | 3, and 4 refused | no | [docs/CABLE-SECRET-RESULT-6.md](docs/CABLE-SECRET-RESULT-6.md) |
| 7 | 15 | 0 | 11, and 4 refused | no | [docs/CABLE-SECRET-RESULT-7.md](docs/CABLE-SECRET-RESULT-7.md) |

The bar was always 0 wrong wires. The bar for right answers was at least 11 of 13 for version 1, and at least 13 of 15 for every later version on the manuals we hold (the bar of "add your own manual" was 12 of 15). The app uses reader version 5. Versions 6 and 7 did not pass, so they are not in the app.

What version 5 does not prove. It drew 12 cables and all 12 were right. The 13th right answer has no drawing: for that cable a paper prints wire colours but no signal names, so the right answer was "the papers do not say". 12 is a small number. With 0 wrong of 12, the true share of wrong cables can still be as high as about 22% (95% limit). So we say "0 wrong of 15 secret cables", and the page shows the makers' pages beside each cable it draws.

"Add your own PDF manual" had its own secret test: 0 wrong, but only 6 of 15 right, under a bar of 12 ([docs/OWN-MANUAL-SECRET-RESULT.md](docs/OWN-MANUAL-SECRET-RESULT.md)). That feature is off.

### Earlier tests of the list answers

The first version of the app also said yes or no for a pair from the lists. These tests are why it no longer does.

| Test | Result | Bar | Passed |
| --- | --- | --- | --- |
| First test, 12 list pairs | 10 matched, 0 wrong yes | 0 wrong yes | yes ([docs/FIRST-TEST.md](docs/FIRST-TEST.md)) |
| Second test, 38 pairs | 35 matched, 1 wrong yes | 0 wrong yes | no ([docs/SECOND-TEST.md](docs/SECOND-TEST.md)) |
| Third test, 30 pairs | 23 matched, 1 wrong yes | 0 wrong yes | no ([docs/THIRD-TEST.md](docs/THIRD-TEST.md)) |
| Sealed name rows, 45 rows where a number differs | 2 ended in a yes | 0 | no ([docs/NAMES-WORK.md](docs/NAMES-WORK.md)) |

Now the app gives no yes or no of its own. The person confirms which list row is theirs, and the app shows that row and its notes as the maker printed them.

## How it works

1. You type the brand and model of the inverter and of the battery.
2. Code finds the rows in the makers' lists that may be your pair. You confirm the one that is yours. The model never picks a row ([engine/confirm.py](engine/confirm.py), [engine/rows.py](engine/rows.py)).
3. The model reads the notes under that row. A note that limits the pair is shown ([engine/notes.py](engine/notes.py)).
4. Code picks the few pages of each manual that hold the communication port ([engine/pages.py](engine/pages.py)). The model reads those pages (as pictures; a web page as text) and gives the CAN-H and CAN-L pins of each side, with the page and the port name ([engine/ask.py](engine/ask.py)).
5. Code checks the reading: a second reader must find the same pins (the text layer, the text scanner, or in some cases the model a second time: see the table below), on the inverter side a port named for parallel, a meter, Ethernet and the like is refused, a port for batteries among themselves is used only when no other port was read, and each wire must join the same signal on both sides, so RS485 pins get no wire ([engine/witness.py](engine/witness.py), [engine/schema.py](engine/schema.py)).
6. The page draws the cable and shows the makers' pages beside it ([engine/present.py](engine/present.py), [app/app.js](app/app.js)). If a manual prints two ports, the page asks which one you have.

### When the model is asked a second time

For each end of the cable, code looks for a second reader of the pins: first the PDF's own text layer, then the words of the text scanner of Windows. Only when those do not settle it, the model is asked a second time: one short new question about a large cut of the page, without its first answer ([engine/witness.py](engine/witness.py), `find_page`). This table says what the code does, case by case. A test runs each row ([tests/test_second_look_table.py](tests/test_second_look_table.py)).

| Case | What the readers find | What happens | Model asked again |
| --- | --- | --- | --- |
| A | The text layer of the page the model named gives other pins | no wire | no |
| B | The text layer or the scanner gives the same pins on a page we sent | the wire is drawn | no |
| C | The scanner gives other pins, the text layer does not, and the scanner's second reading of the cut agrees | the wire is drawn | no |
| D | As C, but the scanner's second reading does not agree | the model gives the pins itself: the same pins draw the wire (two model readings against the scanner), other pins give no wire | yes |
| E | No page gives the same pins in text, and nothing gives other pins. This holds on any PDF page, also on a page with a text layer, and also when the scanner's words were not made | the model gives the pins itself: the same pins draw the wire, other pins give no wire | yes |
| F | As E, the second question gives no answer, and the words print CAN-H and CAN-L but not as our pair | no wire | yes, no answer |
| G | As E, the second question gives no answer, and no words print the pair | the model copies the cells of the table pictures, and code joins each pin number to its label: the same pair inside one table draws the wire | yes, twice |

A paper that is a web page is never asked a second time: there D and E give no wire. So in cases D, E and G the second reader is the same model, not a text reader. In the passing secret test (13 right, 0 wrong, 2 refused of 15 secret cables), 8 of the 12 drawn cables were confirmed at both ends by the text layer or the scanner, and 4 needed the model's second look at one or both ends. All 12 were right ([docs/CABLE-SECRET-RESULT-5.md](docs/CABLE-SECRET-RESULT-5.md)).

The model is Nemotron 3.5 Super VL, called directly on Nebius Token Factory through its OpenAI compatible API ([engine/client.py](engine/client.py)). It reads pictures of manual pages and the text of list notes. No reading is shown before it passes the code checks above; else the person gets "the papers do not say". In some cases the second reading is the same model, asked again.

The app is online at [crossedpair.pages.dev](https://crossedpair.pages.dev). The page and the server run on Cloudflare: the page as static files, and the server as a Python Worker with one Durable Object that keeps the count of money spent ([host/](host/)). The two saved examples open now. Live answers for everyone open on 11 March 2027.

### What the build cost

The live run in the film, on 30 December 2026, was 1 call: 7,273 tokens in, 9,428 tokens out, 23.5 seconds, $0.0107. This repo's ledger counts 466 calls and $3.76 of the free credit, one line for each paid call with its tokens, seconds and dollars. Three lines (428 to 430, test walks through the host) hold only the dollars. Its last line is the film's call ([results/ledger.jsonl](results/ledger.jsonl)). Before the launch, all the tests of Crossed Pair together cost $5.39: the sum of its spend ledgers. The $3.76 of this ledger is one part of it. The other $1.63 is earlier test runs, whose ledgers are not in this repo. The server's hard stop starts from that number (`PRIOR_SPEND_DOLLARS` in [engine/serve.py](engine/serve.py)).

## How to run it on your own computer

You need Python 3.12. The makers' papers are not in git, because they belong to their makers. The fetch script downloads them and checks each one against its saved hash.

Before the commands:

- Open a terminal in the folder of this copy, the folder that holds this README. Every command below runs from there.
- `tools/words.py` needs Windows. On another system it makes no words for picture pages; the app still runs, and the last part of this section says what changes.
- `tools/dev_server.py` keeps running in its terminal. Open a second terminal in the same folder for the tests.

```bash
pip install pymupdf httpx pillow playwright pytest
python -m playwright install chromium
python tools/fetch_papers.py
python tools/words.py
python tools/cut_all_rows.py
python tools/cut_examples.py
python tools/dev_server.py
```

`tools/words.py` reads the words of every manual page with the text reader of Windows (about 9 minutes on our computer). `tools/cut_all_rows.py` cuts the row pictures of the makers' lists (about 1.5 minutes). `tools/cut_examples.py` cuts the pictures of the makers' pages that the two saved examples show. Then open http://127.0.0.1:8765/ in a browser. The local server runs the real code, but it makes no paid call: a stand-in takes the place of the model.

What a typed pair gives with no key: the copy holds one real saved reply of the model, for Victron MultiPlus-II 48/5000 with Deye SE-G5.1 Pro-B ([data/saved-replies/victron-deye.json](data/saved-replies/victron-deye.json)). Type that pair, confirm its row, and the page draws the cable from that reply after all the code checks. The grey hint in the four boxes is that pair. Any other typed pair stops at the cable step, because there is no saved reply for it. When its two manuals are among the papers that `tools/fetch_papers.py` downloads, the page draws no wire and says: "This copy has no saved reading of these two manuals, so it draws no cable here. A live answer reads them." Some pairs use a practice manual that the fetch script does not download; for those the cable step says "No manual for this one" and shows the models we hold. The two buttons "Victron and Deye" and "Felicity and Deye" open saved answers on any computer, with no setup.

Run the tests. Node.js is needed only for the tests of the page's own JavaScript; without it those tests are skipped, so a fresh copy with no Node.js passes fewer and skips more (the table gives both). On a fresh copy some tests are skipped, so the count is lower than ours: the table gives both, and a fresh copy set up by the steps above should give the public copy's numbers. They need the host build, or the saved model replies, which quote the makers' manuals and so are not published. For the same reason, in a fresh copy the wire check sees only the saved example that draws a cable (Victron and Deye), and the label check sees the two saved examples. No test can reach the model: the test setup gives no key and points every client at a dead address ([tests/conftest.py](tests/conftest.py), [tests/test_no_ai_in_tests.py](tests/test_no_ai_in_tests.py)).

```bash
python -m pytest
python tools/shoot_look.py --wires
python tools/label_room.py
python tools/check_readme.py
```

The free text reader (tools/words.py) uses the text reader that comes with Windows. On another system the words of picture pages are not made. Then no scanner words confirm or refuse a pin, and the code asks the model a second time (case E of the table above): with a key, such a cable can still be drawn on the model's two readings.

The website runs on Cloudflare, where Windows' reader cannot run. It uses the words that Windows' reader saved on our computer for every page the host may check ([tools/build_host.py](tools/build_host.py)). When a check needs a second reading of a cut by the scanner that we did not save, the website gets no words, and the code asks the model a second time (case D of the table above).

## Limits

- Only the data cable (CAN) and the settings. Never the power cables, the fuses or the breakers. Follow each maker's manual.
- Only the pairs and manuals that the app holds. For other models the cable step says "No manual for this one" and lists the models it holds.
- 0 wrong of 15 secret cables is a small test. It does not mean the app cannot be wrong. Check the pages it shows.
- A maker's list is a list of tested pairs. Not on the list does not prove that a pair cannot work.
- Makers change their firmware and their lists. Each list row on the page shows the date of its list. A manual's date shows only when the app asks you to choose between two manuals. The other manual dates are in [data/manuals.json](data/manuals.json).
- The live answers cost money from a free credit. When the share for the day is used, or the credit ends, the page says why there is no live answer and offers the two saved examples.

## Licence

Our code is under the MIT licence: see [LICENSE](LICENSE). The makers' manuals and lists, and the page cuts made from them, keep their makers' own terms. They are not part of this repo: `tools/fetch_papers.py` downloads them from the makers. The font files keep their own licence (SIL Open Font License 1.1), and each licence file is beside its font: [Archivo](app/fonts/LICENSE-archivo.txt), [Cascadia](app/fonts/LICENSE-cascadia.txt), [Selawik](app/fonts/LICENSE-selawik.txt).
