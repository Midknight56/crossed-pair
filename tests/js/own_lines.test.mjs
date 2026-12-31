// pdf.js gives a page's text in pieces; app/own-core.mjs joins them into lines as pymupdf makes them (node --test).
import test from "node:test";
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const core = await import(pathToFileURL(resolve(import.meta.dirname, "../../app/own-core.mjs")).href);
// a piece: [x0, base line y, width, size, text]; the page is 595 x 842 points, y from the top
const piece = (x, y, w, size, str, eol = false) => ({ x, y, w, size, str, eol, asc: 1.075, desc: -0.299 });

test("pieces on one base line close together make one line, with a space where a gap stands", () => {
  const lines = core.joinPieces([piece(72, 130, 20, 10, "CAN"), piece(95, 130, 8, 10, "H"), piece(110, 130, 20, 10, "pin")]);
  assert.equal(lines.length, 1);
  assert.equal(lines[0][4], "CAN H pin");
  assert.deepEqual(lines[0].slice(0, 4).map(v => Math.round(v * 100) / 100), [72, 119.25, 130, 132.99]);
  assert.equal(lines[0][5], 10);
});

test("a piece that starts right where the last one ends joins with no space", () => {
  const lines = core.joinPieces([piece(72, 130, 20, 10, "CAN"), piece(92.2, 130, 10, 10, "-H")]);
  assert.equal(lines[0][4], "CAN-H");
});

test("a wide gap, another base line or an end of line starts a new line", () => {
  const lines = core.joinPieces([piece(72, 130, 10, 10, "4"), piece(150, 130, 30, 10, "CAN-H"),
    piece(72, 150, 10, 10, "5", true), piece(90, 150, 30, 10, "CAN-L")]);
  assert.deepEqual(lines.map(l => l[4]), ["4", "CAN-H", "5", "CAN-L"]);
});

test("pieces of only spaces are gaps, never lines", () => {
  const lines = core.joinPieces([piece(72, 130, 20, 10, "Pin"), piece(92, 130, 3, 10, " "), piece(96, 130, 6, 10, "4")]);
  assert.deepEqual(lines.map(l => l[4]), ["Pin 4"]);
});

test("the page text is the lines, one under the other, as engine/own.py page_text", () => {
  assert.equal(core.pageText([[0, 0, 1, 1, "a b", 10], [0, 2, 1, 3, "c", 10]]), "a b\nc\n");
});
