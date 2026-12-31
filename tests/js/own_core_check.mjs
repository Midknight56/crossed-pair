// Runs the cases of tests/test_own_js.py through app/own-core.mjs and prints the answers as one line of JSON.
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const core = await import(pathToFileURL(resolve(import.meta.dirname, "../../app/own-core.mjs")).href);
const { files, labels } = JSON.parse(readFileSync(process.argv[2], "utf8"));
const out = { norm: labels.map(core.normSignal), files: [] };
for (const f of files) {
  const texts = {};
  for (const [p, t] of Object.entries(f.layer)) texts[p] = core.searchText(t, f.ocr[p] || []);
  const score = {}, signals = {};
  for (const [p, t] of Object.entries(texts)) { score[p] = core.scorePage(t); signals[p] = [...core.textSignals(t)].sort(); }
  out.files.push({ search: texts, score, signals, a: core.choosePages(texts, "a"), b: core.choosePages(texts, "b"),
                   can: core.printsCanPins(texts) });
}
console.log(JSON.stringify(out));
