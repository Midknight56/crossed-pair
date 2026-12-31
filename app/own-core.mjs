// The browser's copy of the engine's page rules, for a person's own file.
// No PDF program here: only text. app/own.js feeds it what pdf.js and Tesseract.js read. tests/test_own_js.py runs
// the same cases through this file and through engine/pages.py, engine/schema.py and engine/own.py: every answer must
// be the same. Change both together.

// Python's re module reads \b, \w and \d for all letters and digits, not only a to z; so do these.
const W = "[\\p{L}\\p{N}_]";
const B = `(?:(?<=${W})(?!${W})|(?<!${W})(?=${W}))`;
const py = src => new RegExp(src.replaceAll("\\b", B).replaceAll("\\d", "\\p{Nd}"), "gu");
const PYSPACE = /[\t\n\x0b\x0c\r\x1c-\x1f \x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+/u;
export const split = t => String(t).split(PYSPACE).filter(Boolean);  // Python's str.split()

// engine/pages.py SIGNS: (pattern, weight). Each pattern counts once per page, plus a small bonus for repeats.
const SIGNS = [
  ["\\bcan[ ._-]?h\\b|\\bcanh\\b|\\bcan\\.h\\b", 4],
  ["\\bcan[ ._-]?l\\b|\\bcanl\\b|\\bcah-l\\b|\\bcan\\.l\\b", 4],
  ["\\b(rs)?-?485[ ._-]?[ab]\\b|\\b485_[ab]\\b", 4],
  ["\\bpin ?\\d\\b|\\bpin\\b|\\bbroches?\\b", 3],
  ["rj-?45", 3],
  ["port pin|port definition|définition|terminal definition|affectation des broches", 5],
  ["\\bbms\\b", 2],
  ["\\bpcs\\b", 2],
  ["rs-?485|\\bcan\\b", 2],
  ["lithium mode|li-?bms|batt(ery)? mode|battery type|type de batterie|\\blib\\b|lithium battery communication|communication avec batterie", 4],
  ["protocol|protocole", 2],
  ["baud|kbps|bps\\b", 3],
  ["\\bdip ?\\d?\\b|dip switch|terminal resistance|add switch", 4],
  ["communication", 1],
].map(([src, w]) => [py(src), w]);
const CONTENTS = new RegExp("(\\.\\s?){8,}|contents|table des matières|sommaire", "iu");
const DOTS = /\.{5,}/g;

export function scorePage(text) {
  const t = String(text || "").toLowerCase();
  if (!split(t).length) return 0;
  let score = 0;
  for (const [re, w] of SIGNS) {
    const hits = (t.match(re) || []).length;
    if (hits) score += w + Math.min(hits - 1, 4) * 0.5;
  }
  if (CONTENTS.test(t) && (t.match(DOTS) || []).length >= 3) score *= 0.2;
  return score;
}

export function rankPages(texts, top = 5) {  // texts: {page: text}; [[page, score]] best first, score above zero
  return Object.entries(texts).map(([p, t]) => [Number(p), scorePage(t)]).filter(x => x[1] > 0)
    .sort((a, b) => b[1] - a[1] || a[0] - b[0]).slice(0, top);
}

// engine/schema.py norm_signal and text_signals
export function normSignal(label) {
  let s = String(label).toLowerCase().replace(/[^a-z0-9]/g, "");
  s = s.replaceAll("cah", "can");
  s = s.replace(/^(bat|inv|bms)(?=can|485|rs485)/, "");
  if (s.startsWith("rs485")) s = s.slice(2);
  if (s === "gnd485" || s === "485gnd") return "GND485";
  if (s === "cangnd" || s === "gndcan") return "CANGND";
  if (s.startsWith("485") && s.length === 4) return "RS485" + s[3].toUpperCase();
  const m = /^can\d*(h|hi|high|l|lo|low)\d?$/.exec(s);
  if (m) return m[1].startsWith("h") ? "CANH" : "CANL";
  if (s === "canh" || s === "canhigh") return "CANH";
  if (s === "canl" || s === "canlow") return "CANL";
  if (s === "gnd" || s === "ground") return "GND";
  return s.toUpperCase();
}

export function textSignals(text) {
  const words = split(text), out = new Set();
  for (let i = 0; i < words.length; i++) {
    for (const n of [1, 2, 3]) {
      const sig = normSignal(words.slice(i, i + n).join(" "));
      if (sig === "CANH" || sig === "CANL") out.add(sig);
    }
  }
  return out;
}

// engine/docs.py search_texts for one page: the text layer, then the free reader's words it does not have
export function searchText(layer, ocrWords) {
  const have = new Set(split(layer).map(t => t.toLowerCase())), extra = [];
  for (const t of split((ocrWords || []).map(w => String(w[0])).join(" "))) {
    if (!have.has(t.toLowerCase())) { have.add(t.toLowerCase()); extra.push(t); }
  }
  return extra.length ? (layer + " " + extra.join(" ")).trim() : layer;
}

const both = t => { const s = textSignals(t); return s.has("CANH") && s.has("CANL"); };
export const PAGES_PER_MANUAL = 4, NEXT_PAGES = 2, MAX_PAGES_SENT = 16;  // engine/cable.py, engine/own.py

export function withNextPages(pages, texts) {  // engine/cable.py with_next_pages
  const out = []; let added = 0;
  for (const p of pages) {
    out.push(p);
    const nxt = p + 1;
    if (added < NEXT_PAGES && !pages.includes(nxt) && !out.includes(nxt) && String(nxt) in texts &&
        both(texts[p] || "") && both(texts[nxt])) { out.push(nxt); added += 1; }
  }
  return out;
}

export function choosePages(texts, side) {  // engine/own.py choose_pages
  const top = rankPages(texts, PAGES_PER_MANUAL).map(x => x[0]);
  let want = withNextPages(top, texts);
  if (side === "a") {
    want = want.concat(rankPages(texts, 2 * PAGES_PER_MANUAL).map(x => x[0]),
      want.flatMap(p => [p - 1, p + 1]).filter(q => String(q) in texts));
  }
  return [...new Set(want)].slice(0, MAX_PAGES_SENT).sort((a, b) => a - b);
}

// engine/own.py prints_can_pins: some page names the CAN port (the word CAN in capitals, or a CAN-H or CAN-L label)
const CANWORD = new RegExp(`${B}CAN${B}`, "u");
export const printsCanPins = texts => Object.values(texts).some(t => CANWORD.test(t) ||
  textSignals(t).has("CANH") || textSignals(t).has("CANL"));

// pdf.js gives a page's text in pieces. Pieces on one base line with at most one letter's gap make one line, as
// pymupdf's lines; a gap wider than a small space gets a space. A line: [x0, y0, x1, y1, text, size] in points from
// the top left; its box goes from the font's ascent above the base line to its descent below (as pymupdf).
export function joinPieces(pieces) {
  const lines = [];
  let cur = null, space = false;
  const close = () => { if (cur) lines.push([cur.x0, cur.y0, cur.x1, cur.y1, cur.text, cur.size]); cur = null; space = false; };
  for (const p of pieces) {
    const blank = !String(p.str).trim();
    if (blank) {
      if (cur) space = true;
      if (p.eol) close();
      continue;
    }
    const y0 = p.y - p.asc * p.size, y1 = p.y - p.desc * p.size;
    const gap = cur ? p.x - cur.x1 : 0;
    if (cur && Math.abs(p.y - cur.base) <= 0.2 * Math.max(p.size, cur.size) && gap >= -0.5 * cur.size && gap <= 1.0 * cur.size) {
      const sep = (space || gap > 0.15 * cur.size) && !/\s$/.test(cur.text) && !/^\s/.test(p.str) ? " " : "";
      cur.text += sep + p.str;
      cur.x1 = Math.max(cur.x1, p.x + p.w); cur.y0 = Math.min(cur.y0, y0); cur.y1 = Math.max(cur.y1, y1);
      space = false;
    } else {
      close();
      cur = { x0: p.x, y0, x1: p.x + p.w, y1, text: p.str, size: p.size, base: p.y };
    }
    if (p.eol) close();
  }
  close();
  return lines.map(l => [l[0], l[1], l[2], l[3], l[4].replace(/\s+$/, ""), l[5]]).filter(l => l[4]);
}

export const pageText = lines => lines.map(l => l[4] + "\n").join("");  // engine/own.py page_text

// The plain lines the page says; the host says the same ones (engine/own.py SAY)
export const SAY = {
  big: "This file is over 50 MB. Please add a smaller copy of the manual.",
  pages: "This file has over 600 pages. Please add the manual alone.",
  notpdf: "This file is not a PDF. Please add the manual as a PDF file.",
  password: "This PDF has a password. Please add a copy without one.",
  none: "We found no page in this file that prints CAN pins.",
  broken: "We could not read this file. Please add another copy of the manual.",
};
export const MAX_FILE_BYTES = 50 * 1024 * 1024, MAX_FILE_PAGES = 600;
