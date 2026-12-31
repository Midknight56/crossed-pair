// "Have its manual? Add it.". Loaded only when a person adds a file (app/app.js).
// The PDF is read here, in the browser, and never leaves it: pdf.js gives each page's lines of text and draws the
// pages, Tesseract.js reads every page as the free reader does on our PC (tools/words.py: 300 dpi, at most 2,500 px
// wide), and app/own-core.mjs picks the pages with the engine's rules. Only the picked pages go to the host: their
// lines, the reader's words and one PNG each at 150 dpi. Both programs and the language file come from our own site.
import * as core from "./own-core.mjs";

const at = p => new URL(p, document.baseURI).href;
const SHEET_DPI = 150, OCR_DPI = 300, OCR_MAX_PX = 2500;

export class OwnError extends Error {}

let pdfjsP = null, tessP = null;
function pdfjs() {
  if (!pdfjsP) pdfjsP = import(at("vendor/pdfjs/pdf.min.mjs")).then(m => {
    m.GlobalWorkerOptions.workerSrc = at("vendor/pdfjs/pdf.worker.min.mjs");
    return m;
  });
  return pdfjsP;
}
function tesseract() {
  if (!tessP) tessP = new Promise((ok, bad) => {
    if (window.Tesseract) return ok(window.Tesseract);
    const s = document.createElement("script");
    s.src = at("vendor/tesseract/tesseract.min.js");
    s.onload = () => ok(window.Tesseract);
    s.onerror = () => bad(new OwnError(core.SAY.broken));
    document.head.appendChild(s);
  });
  return tessP;
}

async function startReaders(n) {
  const T = await tesseract();
  const scheduler = T.createScheduler();
  const opts = { workerPath: at("vendor/tesseract/worker.min.js"), corePath: at("vendor/tesseract/core/"),
                 langPath: at("vendor/tesseract/lang"), workerBlobURL: false, gzip: true };
  const workers = await Promise.all(Array.from({ length: n }, () => T.createWorker("eng", 1, opts)));
  workers.forEach(w => scheduler.addWorker(w));
  return scheduler;
}

async function draw(page, dpi) {
  const vp = page.getViewport({ scale: dpi / 72 });
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(vp.width); canvas.height = Math.round(vp.height);
  const ctx = canvas.getContext("2d", { alpha: false });
  ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, canvas.width, canvas.height);
  await page.render({ canvasContext: ctx, viewport: vp, canvas }).promise;
  return canvas;
}

function pngBase64(canvas) {
  return new Promise(ok => canvas.toBlob(b => {
    const r = new FileReader();
    r.onload = () => ok(String(r.result).split(",")[1]);
    r.readAsDataURL(b);
  }, "image/png"));
}

function linesOf(pdf, page, content) {
  const vp = page.getViewport({ scale: 1 });
  const pieces = [];
  for (const it of content.items) {
    if (!("str" in it)) continue;
    const tx = pdf.Util.transform(vp.transform, it.transform);
    const size = Math.hypot(tx[2], tx[3]) || Math.abs(it.height) || 1;
    const st = content.styles[it.fontName] || {};
    pieces.push({ x: tx[4], y: tx[5], w: Math.abs(it.width), size, str: it.str, eol: !!it.hasEOL,
                  asc: st.ascent || 0.8, desc: st.descent || -0.2 });
  }
  return core.joinPieces(pieces).map(l => [...l.slice(0, 4).map(v => Math.round(v * 100) / 100), l[4], Math.round(l[5] * 100) / 100]);
}

function ocrWords(data, dpi) {  // as tools/tesseract_words.mjs: [text, x0, y0, x1, y1, line] in points
  const s = 72 / dpi, r = v => Math.round(v * s * 10) / 10, out = [];
  let li = 0;
  for (const b of data.blocks || []) for (const p of b.paragraphs) for (const l of p.lines) {
    for (const w of l.words) out.push([w.text, r(w.bbox.x0), r(w.bbox.y0), r(w.bbox.x1), r(w.bbox.y1), li]);
    li += 1;
  }
  return out;
}

// side: "a" (inverter) or "b" (battery). step(text): what the page says while it works.
// detail (tools/own_measure.py only): also every page's lines and words, which never go to the host.
// opts.skipTextPages: no free reader on a page with 20 or more words of its own and no picture
// (off until tools/own_measure.py shows the same pages and answers on all 59 papers).
export async function readFile(file, side, step = () => {}, detail = false, opts = {}) {
  const t0 = performance.now(), times = {};
  if (file.size > core.MAX_FILE_BYTES) throw new OwnError(core.SAY.big);
  const bytes = new Uint8Array(await file.arrayBuffer());
  const head = new TextDecoder("latin1").decode(bytes.subarray(0, 1024));
  if (!head.includes("%PDF-")) throw new OwnError(core.SAY.notpdf);
  step("Opening your file.");
  const pdf = await pdfjs();
  let doc, task;
  try {
    task = pdf.getDocument({ data: bytes, cMapUrl: at("vendor/pdfjs/cmaps/"), cMapPacked: true,
      standardFontDataUrl: at("vendor/pdfjs/standard_fonts/"), wasmUrl: at("vendor/pdfjs/wasm/"),
      iccUrl: at("vendor/pdfjs/iccs/"), isEvalSupported: false, enableXfa: false, useSystemFonts: false });
    doc = await task.promise;
  } catch (e) {
    if (task) task.destroy();
    throw new OwnError(e && e.name === "PasswordException" ? core.SAY.password
      : e && e.name === "InvalidPDFException" ? core.SAY.notpdf : core.SAY.broken);
  }
  try {
    const n = doc.numPages;
    if (n > core.MAX_FILE_PAGES) throw new OwnError(core.SAY.pages);
    const lines = {}, size = {}, skip = new Set();
    const PICTURE = new Set([pdf.OPS.paintImageXObject, pdf.OPS.paintInlineImageXObject, pdf.OPS.paintImageMaskXObject,
      pdf.OPS.paintImageXObjectRepeat, pdf.OPS.paintInlineImageXObjectGroup, pdf.OPS.paintImageMaskXObjectGroup,
      pdf.OPS.paintImageMaskXObjectRepeat, pdf.OPS.paintSolidColorImageMask].filter(x => x !== undefined));
    for (let p = 1; p <= n; p++) {
      const page = await doc.getPage(p);
      const vp = page.getViewport({ scale: 1 });
      size[p] = [Math.round(vp.width * 100) / 100, Math.round(vp.height * 100) / 100];
      lines[p] = linesOf(pdf, page, await page.getTextContent());
      if (opts.skipTextPages && core.split(lines[p].map(l => l[4]).join(" ")).length >= 20) {
        const ops = await page.getOperatorList();
        if (!ops.fnArray.some(f => PICTURE.has(f))) skip.add(p);
      }
      page.cleanup();
    }
    times.text = (performance.now() - t0) / 1000;
    // the free reader on every page, as on our PC; a few readers at once, one page drawn ahead of each
    const readers = Math.max(1, Math.min(4, (navigator.hardwareConcurrency || 2) - 1));
    step(`Reading your file: page 1 of ${n}.`);
    const scheduler = await startReaders(readers);
    const ocr = {};
    try {
      let next = 1, done = 0;
      const one = async () => {
        while (next <= n) {
          const p = next++;
          if (skip.has(p)) { ocr[p] = []; done += 1; continue; }
          const page = await doc.getPage(p);
          const dpi = Math.round(Math.min(OCR_DPI, OCR_MAX_PX * 72 / size[p][0]));
          const canvas = await draw(page, dpi);
          page.cleanup();
          const { data } = await scheduler.addJob("recognize", canvas, {}, { blocks: true });
          ocr[p] = ocrWords(data, dpi);
          canvas.width = canvas.height = 0;
          done += 1;
          step(`Reading your file: page ${Math.min(done + 1, n)} of ${n}.`);
        }
      };
      await Promise.all(Array.from({ length: readers }, one));
    } finally {
      await scheduler.terminate();
    }
    times.ocr = (performance.now() - t0) / 1000 - times.text;
    step("Finding the pages with the port table.");
    const texts = {};
    for (let p = 1; p <= n; p++) texts[p] = core.searchText(core.pageText(lines[p]), ocr[p]);
    if (!core.printsCanPins(texts)) throw new OwnError(core.SAY.none);
    const chosen = core.choosePages(texts, side);
    const sent = [];
    for (const p of chosen) {
      const page = await doc.getPage(p);
      const canvas = await draw(page, SHEET_DPI);
      sent.push({ n: p, w: size[p][0], h: size[p][1], lines: lines[p], ocr: ocr[p], png: await pngBase64(canvas) });
      canvas.width = canvas.height = 0;
      page.cleanup();
    }
    times.pictures = (performance.now() - t0) / 1000 - times.text - times.ocr;
    times.all = (performance.now() - t0) / 1000;
    const bytesSent = sent.reduce((s, x) => s + x.png.length * 3 / 4, 0);
    window.__ownStats = Object.assign(window.__ownStats || {}, { [side]: { pages: n, chosen, times, readers,
      png_bytes: Math.round(bytesSent), ocr_skipped: skip.size } });
    return detail ? { pages: n, sent, all: { lines, ocr, size, chosen } } : { pages: n, sent };
  } finally {
    await task.destroy();  // the file's pages leave the browser's memory
  }
}
