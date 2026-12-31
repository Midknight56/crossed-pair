// Crossed Pair, the real page. The step "Is this your inverter?"; the look of
// a dark bench with the cable, the papers below.
// It talks to one route, POST /api/answer. The first call finds the rows in code; the second call sends the
// person's answer to one row. The page never decides anything itself: it shows what the server sends.
(function () {
  const API = window.CP_API || "/api/answer";
  // The judge link, /#judge=<code>: the code is kept in this tab only and taken out of the address bar at once. It goes
  // only as the X-Judge-Code header of the POST to our own API: never in a query, a body, a link, a log or the page.
  const judge = (() => {
    const m = /^#judge=([A-Za-z0-9_-]{8,200})$/.exec(location.hash);
    if (m) {
      try { sessionStorage.setItem("cp_judge", m[1]); } catch (e) { /* storage off: the public door */ }
    }
    if (location.hash.startsWith("#judge=")) history.replaceState(null, "", location.pathname + location.search);
    try { return sessionStorage.getItem("cp_judge"); } catch (e) { return null; }
  })();
  const ownApi = new URL(API, location.href).origin === location.origin;
  const apiHeaders = () => Object.assign({ "Content-Type": "application/json" }, judge && ownApi ? { "X-Judge-Code": judge } : {});
  const $ = id => document.getElementById(id);
  const out = $("out");
  // "(code check)" is a note for us in the server's words, never words for the screen
  const esc = s => String(s == null ? "" : s).replace(/\s*\(code check\)/g, "").replace(/[&<>"]/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
  const nm = s => `<span style="white-space:nowrap">${esc(s)}</span>`;
  const pgs = s => esc(s).replace(/pages? \d+/g, m => `<span style="white-space:nowrap">${m}</span>`);  // "page" never breaks from its number
  let ask = null, refused = [], shown = false;  // shown: may a cable be drawn (app/config.json, the server's switch)
  // A person's own file: on only when the server says so; files: the read pages by side
  let ownOn = false, lastConfirm = null, lastRes = null, files = {}, ownError = null, ownStep = null;
  // live_opens: the server's first public day (engine/serve.py PUBLIC_FIRST_DAY, UTC-5). Before it, one line by the
  // button says so; a judge link is open already, so it gets no line
  const ready = fetch("config.json").then(r => r.json()).then(c => {
    shown = c.cables_shown === true;
    const today = new Date(Date.now() - 5 * 3600e3).toISOString().slice(0, 10);
    if (c.live_opens && today < c.live_opens && !judge) {
      $("liveline").textContent = `Live answers open on ${when(c.live_opens)}. The two examples work now.`;
      $("liveline").hidden = false;
    }
  }).catch(() => {});
  const EX_HELD = { "victron-deye": "the pin numbers are different on each end: read both pin tables" };

  // The first screen and the form; every answer hides the first screen, "Change" brings it back.
  // The browser's Back goes one step back in the app: every screen the server answers with, and
  // the form, is one step in the tab's history. The typed words stay in their boxes.
  const steps = [];
  function step(entry) {
    steps.push(entry);
    history.pushState({ cp: steps.length - 1 }, "");
  }
  history.replaceState({ cp: -1 }, "");
  window.addEventListener("popstate", ev => {
    const n = ev.state && typeof ev.state.cp === "number" ? ev.state.cp : -1, e = steps[n];
    if (!e || e.first) return showFirst(true);
    ask = e.ask; refused = e.refused.slice();
    render(e.res, true);
  });

  function showFirst(fromHistory) {
    if (fromHistory !== true) step({ first: true });
    ["first", "ready", "ask", "askwrap"].forEach(i => $(i).classList.remove("hidden"));
    $("pairline").classList.add("hidden");
    out.innerHTML = ""; $("work").textContent = "";
    $("safety").textContent = SAFE;
    if (window.drawFirst) window.drawFirst();
  }
  function leaveFirst() { $("first").classList.add("hidden"); $("ready").classList.add("hidden"); }
  // the dark bench (an "instrument" in the model): the words left, the drawing or the paper right
  function bench(copy, right, cls) {
    return `<section class="instrument"><div class="wrap answer-grid${cls ? " " + cls : ""}"><div class="answer-copy">${copy}</div>${right || ""}</div></section>`;
  }
  function stateBox(cls, text, again) {
    const busy = cls === "loading" ? `<div class="busy-plug" aria-hidden="true">${cableSVG([])}</div>` : "";
    out.innerHTML = `<section class="state ${cls}" role="${cls === "error" ? "alert" : "status"}"><div class="wrap state-in">${busy}<div>
      <p class="state-text">${esc(text)}</p>${again ? `<button type="button" class="action" id="again">Back to the start</button>` : ""}</div></div></section>`;
    if (again) $("again").onclick = () => { showFirst(); $("ib").focus(); };
  }
  function showPair() {
    $("askwrap").classList.add("hidden");
    $("pairline").classList.remove("hidden");
    $("pairline").innerHTML = `<div class="selected-device"><svg class="icon" aria-hidden="true"><use href="#i-inverter"/></svg><div><span>Inverter</span><strong>${
      esc(ask.inverter.brand + " " + ask.inverter.model)}</strong></div></div><div class="selected-device"><svg class="icon" aria-hidden="true"><use href="#i-battery"/></svg><div><span>Battery</span><strong>${
      esc(ask.battery.brand + " " + ask.battery.model)}</strong></div></div><a class="change" href="#" id="change"><svg class="icon" aria-hidden="true"><use href="#i-edit"/></svg>Change</a>`;
    $("change").onclick = ev => { ev.preventDefault(); showFirst(); $("im").focus(); };
  }

  function marked(text, spans) {
    let s = "", at = 0;
    for (const [a, b] of spans || []) { s += esc(text.slice(at, a)) + "<mark>" + esc(text.slice(a, b)) + "</mark>"; at = b; }
    return s + esc(text.slice(at));
  }
  function stop(t) {  // a part that ends with no mark gets a full stop, so the parts of one line do not run together
    t = String(t || "").trim();
    return !t || /[.!?:]$/.test(t) ? t : t + ".";
  }
  function when(d) {
    if (!d) return "";
    const t = new Date(d + "T12:00:00");
    return isNaN(t) ? d : t.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
  }
  function listLine(meta, doc, page) {
    const m = (meta || {})[doc] || {};
    const words = `${esc(m.title || doc)}${m.date ? ", " + esc(when(m.date)) : ""}${page ? ", " + pgs("page " + page) : ""}`;
    // the list's own address, when it answered (data/link_ok.json), at the page for a PDF
    return m.link ? `<a href="${esc(m.link + (m.pdf && page ? "#page=" + page : ""))}" target="_blank" rel="noopener">${words}</a>` : words;
  }
  function rowFigure(r, meta) {
    // the column names as our own text: always on a phone (the phone picture is the model cell alone), and on a
    // computer only when the picture has no head of its own
    // A phone picture of the model cell alone gets only that cell's column name (the last one): Brand is not in it.
    const one = r.head_in_picture && r.picture_phone && r.picture_phone !== r.picture;
    // the phone picture leaves out the Brand cell, so its words stand under the column name
    const bi = (r.columns || []).findIndex(c => /brand/i.test(c));
    const brand = bi >= 0 ? (String(r.row || "").split(" | ")[bi] || "").trim() : "";
    const cols = r.columns && r.columns.length
      ? (one ? `<div class="cols cols-wide">Columns: ${r.columns.map(esc).join(" · ")}</div><div class="cols cols-cell">Column: ${esc(r.columns[r.columns.length - 1])}${
        brand ? ` · ${esc(r.columns[bi])}: ${esc(brand)}` : ""}</div>`
        : `<div class="cols">Columns: ${r.columns.map(esc).join(" · ")}</div>`) : "";
    const tall = r.ref && r.ref.col !== undefined ? ' class="tall"' : "";
    const phone = r.picture_phone && r.picture_phone !== r.picture ? `<source media="(max-width: 700px)" srcset="${esc(r.picture_phone)}">` : "";
    return `<figure class="rowcut paper"><div class="paper-frame">${cols}<picture>${phone}<img${tall} src="${esc(r.picture)}" alt="Row of the maker's list: ${esc(r.row)}"></picture></div>` +
      `<figcaption class="cite">${listLine(meta, r.doc, r.page)}</figcaption></figure>`;
  }
  const LONG_CELL = 80;  // letters: a longer cell shows only its matching piece first
  function namesTable(r) {
    if (r.item && (r.cell || "").length > LONG_CELL) {
      const means = r.item !== r.printed
        ? `<tr><th>The list means</th><td>${marked(r.printed, r.printed_marks)}</td></tr>` : "";
      return `<table class="names"><tr><th>List</th><td>${esc(r.list_name || "")}</td></tr><tr><th>The list prints</th><td>${
        means ? esc(r.item) : marked(r.printed, r.printed_marks)}</td></tr>${means}<tr><th>Yours</th><td>${marked(r.typed, r.typed_marks)}</td></tr></table>`;
    }
    // remark a: "The list prints" only for letters the row really prints; an opened slash name is "The list means"
    const rows = r.label === "means"
      ? `<tr><th>The list prints</th><td>${esc(r.cell)}</td></tr><tr><th>The list means</th><td>${marked(r.printed, r.printed_marks)}</td></tr>`
      : `<tr><th>The list prints</th><td>${marked(r.printed, r.printed_marks)}</td></tr>`;
    return `<table class="names">${rows}<tr><th>Yours</th><td>${marked(r.typed, r.typed_marks)}</td></tr></table>`;
  }
  function hint(r) {
    if (r.kind === "same") return "The same name. Look at the nameplate on the side of your inverter to be sure.";
    if (r.why === "the list names the brand, not the model") return "The list names your inverter's brand, not each model. Is yours one of them?";
    return "The names differ in the marked letters. Look at your nameplate. Is this row yours?";
  }

  function showConfirm(res) {
    const r = res.rows.find(x => x.can_confirm);
    const left = res.rows.filter(x => x.can_confirm).length;
    showPair();
    out.innerHTML = `<section class="fig confirm" id="fig">${bench(`<p class="stepno">Your inverter${left > 1 ? ` · row 1 of ${left}` : ""}</p>
      <h1 class="q">${esc(res.question)}</h1>${namesTable(r)}<p class="lead hint">${esc(hint(r))}</p>
      <div class="btns"><button class="action main" id="yes">Yes, this is mine</button><button class="action quiet" id="no">No</button></div>
      <p class="next">Next: what this row says about your battery, and any note of the list that limits this pair.</p>${
      r.item && (r.cell || "").length > LONG_CELL ? `<details class="whole-cell"><summary>Show the whole cell</summary><p>${esc(r.cell)}</p></details>` : ""}`,
      rowFigure(r, res.meta), "row-grid")}</section>`;
    $("yes").onclick = () => send({ ref: r.ref, answer: "yes" });
    $("no").onclick = () => { send({ ref: r.ref, answer: "no", refused: refused.slice() }); refused.push(r.ref); };
  }

  // Found in our own test walk: swapped boxes or a typing mistake, asked before the row question. The page never
  // changes a name by itself: the person taps.
  function showNames(res) {
    showPair();
    const typed = side => `${esc(ask[side].brand)} ${nm(ask[side].model)}`;  // a model name never breaks over two lines
    const body = res.swap
      ? `<h1 class="q">It looks like the two boxes are swapped.</h1>
        <p class="lead hint">${typed("inverter")} is a battery. ${typed("battery")} is an inverter.</p>
        <div class="btns one"><button class="action main" id="swap">Swap them</button><button class="action quiet" id="fix">Check the names I typed</button></div>`
      : `<h1 class="q">Did you mean <span>${res.maybe.length > 1 ? "one of these names?" : "this name?"}</span></h1>
        <p class="lead hint">${res.maybe.length > 1 ? "We hold manuals for names close to the one you typed." : "We hold a manual for a name close to the one you typed."}</p>
        <div class="btns one">${res.maybe.map(m => `<button type="button" class="action main maybe" data-side="${esc(m.side)}" data-brand="${esc(m.brand)}" data-model="${esc(m.model)}">${esc(m.brand)} ${esc(m.model)}</button>`).join("")}<button class="action quiet" id="keep">Keep what I typed</button></div>`;
    out.innerHTML = `<section class="fig silent names">${bench(`<p class="stepno">The names</p>${body}`, "", "row-grid")}</section>`;
    if ($("swap")) $("swap").onclick = () => {
      [$("ib").value, $("bb").value] = [$("bb").value, $("ib").value];
      [$("im").value, $("bm").value] = [$("bm").value, $("im").value];
      $("ask").requestSubmit();
    };
    if ($("fix")) $("fix").onclick = () => { showFirst(); $("ib").focus(); };
    if ($("keep")) $("keep").onclick = () => send({ answer: "keep_names" });
  }

  function pagesList(res) {
    const items = Object.entries(res.pages || {}).map(([doc, pages]) =>
      `<li>${listLine(res.meta, doc)}: page${pages.length > 1 ? "s" : ""} ${pages.join(", ")}</li>`).join("");
    return items ? `<p class="hint">Read these pages yourself. Your inverter may be printed under another name.</p><ul class="pages">${items}</ul>` : "";
  }

  function showNotFound(res) {
    const other = (res.rows || []).find(x => !x.can_confirm);
    if (other) {  // a row whose number differs: another model, never a yes
      showPair();
      out.innerHTML = `<section class="fig other notfound">${bench(`<p class="stepno">Your inverter</p>
        <h1 class="q">Not your inverter: <span>another model</span></h1>${namesTable(other)}
        <p class="lead hint">A number differs: ${esc(other.why.replace(", the nameplate", ", your nameplate"))}. So this row cannot answer for your inverter.</p>
        <p class="do">No other row of this list names your inverter.</p>
        <div class="btns one">${res.cable_question ? `<button class="action main" id="cable">See what the two manuals say</button>` : ""}<button class="action${res.cable_question ? " quiet" : " main"}" id="fix">Check the name I typed</button></div>`,
        rowFigure(other, res.meta), "row-grid")}</section>`;
    } else {
      showPair();
      const box = { battery: "Your battery", pair: "Your pair" }[res.side] || "Your inverter";  // the box not found
      out.innerHTML = `<section class="fig silent notfound">${bench(`<p class="stepno">${box}</p>
        <h1 class="q">${esc(res.text)}</h1>
        <p class="lead hint">A maker's list is a yes list. A pair that is not on it may still work. The list cannot tell you.</p>
        <div class="btns one">${res.cable_question ? `<button class="action main" id="cable">See what the two manuals say</button><button class="action quiet" id="fix">Check the name I typed</button>` : `<button class="action main" id="fix">Check the name I typed</button>`}</div>`,
        pagesList(res) ? `<div class="pages-box">${pagesList(res)}</div>` : "", "row-grid")}</section>`;  // phone: question first
    }
    if (!res.cable_question && (res.no_manual || []).length) {  // no button that can only end in "No manual"
      const why = document.createElement("p");
      why.className = "do no-manual";
      why.textContent = `We hold no manual for ${res.no_manual.join(" or for ")}, so we cannot read its pins.`;
      $("fix").closest(".btns").before(why);
    }
    if ($("cable")) $("cable").onclick = () => send({ answer: "cable", refused: refused.slice() });
    $("fix").onclick = () => { showFirst(); $("im").focus(); $("im").select(); };
  }

  // Answer screen V2.
  // No yes and no blocks: the maker's own row and words on the left, the cable from the two manuals on the right.
  // The server builds the view (engine.present, engine.rowview); this page only draws it.
  const WORD = `<p class="word">This is the maker's word. We only read it.</p>`;
  const SAFE = "Data cable and settings only. Follow each maker's manual.";

  function sideOf(title) { return String(title || "").split(":")[0]; }

  // A cut of the maker's page: the real cut, its source line under it. A whole page (no table found) fills the card
  // and a tap opens it.
  // a manual's title: a link to its address (data/manuals.json), in a new tab, at the page for a PDF
  function srcLink(p) {
    return p.link ? `<a href="${esc(p.link)}" target="_blank" rel="noopener">${pgs(p.source)}</a>` : pgs(p.source);
  }
  function cutImg(p) {
    const img = `<img src="${esc(p.picture)}" alt="${esc(p.source)}"${p.whole ? ' class="wholepage"' : ""}>`;
    return p.whole ? `<a class="wholepage" href="${esc(p.picture)}" target="_blank" rel="noopener">${img}</a>` : img;
  }
  function paperFig(p, cls) {
    // a ringed cell whose letters differ from our name says so under the picture ("CAH-L" for pin 5)
    const notes = (p.printed_notes || []).map(t => `<span class="printed-note">${esc(t)}</span>`).join("");
    return `<figure class="paper proof${cls ? " " + cls : ""}"><div class="paper-frame">${cutImg(p)}</div><figcaption class="cite">${srcLink(p)}${notes}</figcaption></figure>`;
  }

  // "Inverter pins" and "Battery pins": the cut, its source, and the pins of that side that carry no wire
  function paperBox(p, v) {
    const side = sideOf(p.title), empty = ((v && v.leave_empty) || []).filter(e => e.side === side);
    const body = p.picture ? paperFig(p) : `<div class="paper proof"><div class="paper-frame"><table class="typed"><tr><th>Pin</th><th>Label</th></tr>${
      p.rows.map(r => `<tr class="${p.used.includes(r[0]) ? "used" : ""}"><td>Pin ${esc(r[0])}</td><td>${esc(r[1])}</td></tr>`).join("")}</table></div><p class="cite">${srcLink(p)}</p></div>`;
    return `<article><h2>${esc(side)} pins</h2>${p.picture ? "" : `<p class="typed-note">${esc(p.title)}</p>`}${body}${
      empty.length ? `<h3 class="empty-h">Leave these pins empty</h3>` : ""}${
      empty.map(e => `<p class="empty-pins">${esc(e.why)}${e.page ? ` <span class="cite">Page ${esc(e.page)}</span>` : ""}</p>`).join("")}</article>`;
  }

  // The maker's list row: the row picture and what it says, with the maker's notes
  function rowEvidence(a) {
    const rv = a.row_view || {};
    // no row picture and no cells: no row of the list names this pair (an invented battery), so no raw words
    if (!rv.picture && !(rv.cells || []).length) return "";
    const cite = `${esc(rv.list || "")}${rv.date ? ", " + esc(when(rv.date)) : ""}${rv.page ? ", " + pgs("page " + rv.page) : ""}`;
    const pic = rv.picture ? `<figure class="paper bigrow" data-letter="${esc(rv.letter_px || "")}"><div class="paper-frame"><img class="whole" src="${esc(rv.picture)}" alt="The maker's row">${(rv.picture_parts || []).map((src, k) =>
      `<img class="part" src="${esc(src)}" alt="The maker's row, part ${k + 1} of 2">`).join("")}</div><figcaption class="cite">${cite}</figcaption></figure>` :
      `<div class="paper"><div class="paper-frame"><table class="typed"><tr>${rv.cells.map(c => `<th>${esc(c[0])}</th>`).join("")}</tr><tr>${
        rv.cells.map(c => `<td>${esc(c[1])}</td>`).join("")}</tr></table></div><p class="cite">${cite}</p></div>`;  // labelled cells
    // the printed piece of a long cell, never the whole cell: the picture beside it shows the whole row
    const as = rv.item || rv.cell_printed, said = as && as !== rv.printed && as.length <= LONG_CELL ? ` (printed ${esc(as)})` : "";
    const names = rv.printed ? `<p class="names2">This row is for ${marked(rv.printed, rv.printed_marks)}${said}. Yours reads ${marked(rv.typed || "", rv.typed_marks)}.</p>` : "";
    return `<section class="evidence-row maker-row"><div class="evidence-copy"><h2>The maker's list</h2>${names}${
      rv.battery_words ? `<p>${esc(rv.battery_words)}</p>` : ""}${WORD}</div>${pic}</section>`;
  }
  // The maker's notes of this row (a rule out or a condition, as printed, with its mark and page), and the line
  // that the row or its notes could not be settled. Shown beside the drawing, so they are read before the cable.
  function rowNotes(a) {
    const rv = a.row_view || {};
    const silent = a.verdict === "papers_silent" ? `<p class="silent-line"><b>${esc(a.reason)}.</b></p>` : "";
    const notes = (rv.notes || []).map(n => `<div class="warn caution soft"><svg class="icon" aria-hidden="true"><use href="#i-warning"/></svg><div><b>The maker's note${n.mark ? " " + esc(n.mark) : ""}${n.page ? ", page " + esc(n.page) : ""}</b><q>${esc(n.text)}</q></div></div>`).join("");
    return silent || notes ? `<div class="row-notes">${silent}${notes}</div>` : "";
  }
  function noListEvidence(a, v) {
    return `<section class="evidence-row nolist"><div class="evidence-copy"><h2 class="nolist-h">${esc(a.text)}</h2><p class="caveat">${esc(a.caveat)}</p>${
      v.summary ? `<p>${esc(v.summary)}</p>` : ""}</div></section>`;
  }
  function settingsEvidence(a, v) {
    if (!v.settings) return "";
    const mine = (a.setting ? [`<li><b class="mono">${esc(a.setting)}</b> <span class="cite">as printed in the row</span> The row does not say where to set it.</li>`] : [])
      .concat(v.settings.filter(s => s.for_this_pair).map(s => `<li><b class="mono">${esc(s.setting)}</b> <span class="cite">${srcLink(s)}</span></li>`));
    const others = v.settings.filter(s => !s.for_this_pair).map(s => `<p>${esc(stop(s.setting))} <span class="cite">${pgs(stop(s.source))}</span> ${esc(stop(s.note || ""))}</p>`).join("");
    const none = `<p><b>No setting for this pair.</b> ${a.verdict === "no_list" ? "No list names this pair." : "The row prints no setting."}</p>`;
    return `<section class="settings-note blocks"><h2>Settings</h2><div class="panel">${mine.length ? `<ul class="set-list">${mine.join("")}</ul>` : none}${others}</div></section>`;
  }
  function evidenceOf(a, v) {
    const pins = v.papers && v.papers.length ? `<div class="pin-evidence proofs">${v.papers.map(p => paperBox(p, v)).join("")}</div>` : "";
    const loose = (v.leave_empty || []).filter(e => !e.side).map(e => `<p class="empty-pins loose">${esc(e.why)}${e.page ? ` <span class="cite">Page ${esc(e.page)}</span>` : ""}</p>`).join("");
    const left = a.verdict === "no_list" ? noListEvidence(a, v) : rowEvidence(a);
    return `<div class="wrap evidence">${pins}${loose}${v.leave_empty || v.settings ? settingsEvidence(a, v) : ""}${left}</div>`;
  }

  // No dead end: the models we hold for that side, by brand
  function heldList(h) {
    if (h.sides) return h.sides.map(heldList).join("");  // neither box is held: the inverters, then the batteries
    const by = {};
    h.models.forEach(m => (by[m.brand] = by[m.brand] || []).push(m.model));
    return `<div class="heldlist"><p>We hold manuals for these ${h.side === "inverter" ? "inverters" : "batteries"}:</p>${
      Object.entries(by).map(([brand, ms]) => `<div class="heldbrand"><span>${esc(brand)}</span><div>${
        ms.map(m => `<button type="button" class="held" data-side="${esc(h.side)}" data-brand="${esc(brand)}" data-model="${esc(m)}">${esc(m)}</button>`).join("")}</div></div>`).join("")}</div>`;
  }

  // "Have its manual? Add it.": for each side with no manual, one after the other
  const SIDE_OF = { inverter: "a", battery: "b" };
  function ownBox(v) {
    const side = (v.lack || []).find(s => !files[SIDE_OF[s]]);
    if (!side) return "";
    const part = ask[side], first = (v.lack || []).length > 1 && side === "battery" && files.a;
    const body = ownStep
      ? `<p class="big">${esc(ownStep)}</p><p class="or">Your file stays in this browser.</p>`
      : `<svg class="icon drop-icon" aria-hidden="true"><use href="#i-file"/></svg><p class="big">Drop the PDF here</p><p class="or">the ${esc(part.brand + " " + part.model)} user manual</p><button class="action pick" type="button" id="pick">Choose a file</button>`;
    return `<div class="own" id="own" data-side="${esc(side)}"><h2>${first ? "Now the battery's manual. Add it." : "Have its manual? Add it."}</h2>
      <div class="drop${ownStep ? " busy" : ""}" id="drop"><div>${body}</div></div>
      <input type="file" id="ownfile" accept="application/pdf,.pdf" hidden>
      ${ownError ? `<p class="err" role="alert">${esc(ownError)}</p>` : ""}
      <p class="small">We read it in your browser and send only the pages with the port table. We do not keep it.</p></div>`;
  }
  const maybes = v => (v.maybe || []).map(m => `<button type="button" class="maybe" data-side="${esc(m.side)}" data-model="${esc(m.model)}">Did you mean ${esc(m.brand)} ${esc(m.model)}?</button>`).join("");

  // The bench drawing: the two sockets, their pin names and numbers, and the wires, all from the answer's data
  function drawing(v) {
    const title = s => `<div class="port-title">${esc(s.side)}${s.port ? ` <span>·</span> ${esc(s.port)}` : ""}</div>${
      s.source ? `<p class="port-source">${srcLink(s)}</p>` :  // its manual's address, when it answered
      s.doc ? `<p class="port-source">${esc(s.doc)}${s.page ? ", " + pgs("page " + s.page) : ""}</p>` : ""}`;
    const none = !v.wires.length;
    return `<figure class="answer-drawing plugs" id="plugs">${title(v.a)}
      ${v.noport && !Object.keys(v.a.pins).length ? `<p class="noport">${esc(v.noport)}</p>` : ""}
      <div class="signal-scale" id="aname"></div><div class="pin-scale" id="anum"></div>
      <div class="${none ? "empty-drawing" : "drawn"}"><div class="plug-art" id="cableart"></div>${none ? "<span>No wire</span>" : ""}</div>
      <div class="pin-scale" id="bnum"></div><div class="signal-scale lower" id="bname"></div>
      ${v.noport && !Object.keys(v.b.pins).length ? `<p class="noport">${esc(v.noport)}</p>` : ""}
      <figcaption>${title(v.b)}</figcaption>
      ${v.pin_one && !none ? `<p class="pin-one">${pinOneIcon()}<span>${esc(v.pin_one)}</span></p>` : ""}</figure>`;
  }

  // a port the paper names as another connector (a 6 pin terminal) is never drawn as an 8 pin plug
  function notPlug(v) {
    return `<figure class="answer-drawing not-plug">${v.not_plug.map(x => `<p class="noport">${esc(x.say)}</p>`).join("")}</figure>`;
  }

  function askBox(v) {
    return v.ask_maker ? `<div class="ask-maker"><h2>${esc(v.ask_maker.title)}</h2><div class="question-box"><p><code id="askline">${esc(v.ask_maker.line)}</code></p><button type="button" class="action copy-button" id="copy"><svg class="icon" aria-hidden="true"><use href="#i-copy"/></svg><span id="copylabel">Copy</span></button></div></div>` : "";
  }

  function cableCopy(v, pickedLabel, notes) {
    const picked = pickedLabel ? `<p class="picked">You picked: ${esc(pickedLabel)}. <button type="button" class="linkish" id="unpick">Pick again</button></p>` : "";
    if (!v.wires.length) {
      const who = v.ask_maker ? v.ask_maker.title.replace("Ask the maker of the ", "") : "";
      const h = v.noport && who ? `No ${esc(who)} <span>pin table</span>` : esc(v.heading);
      return `${picked}<h1 class="cable-h">${h}</h1><p class="lead">${esc(v.summary || "")}</p>${notes || ""}<p class="reference caption">${esc(v.caption)}</p>${
        askBox(v)}`;
    }
    const rows = v.wires.map(w => {
      const c = wireColour(w.a);
      const short = /high/i.test(w.signal || "") ? "CAN-H" : /low/i.test(w.signal || "") ? "CAN-L" : (w.signal || "");
      return `<div class="connection"><span class="signal-name"><span class="wire-sample${c.striped ? " striped" : " solid"}" style="--wire:${c.colour}" aria-hidden="true"></span><abbr title="${esc(w.signal || "")}">${esc(short)}</abbr></span>
        <span class="route" aria-label="Inverter pin ${w.a} to battery pin ${w.b}">${w.a} <svg class="icon" aria-hidden="true"><use href="#i-arrow"/></svg> ${w.b}</span></div>`;
    }).join("");
    return `${picked}<h1 class="cable-h">Your data cable</h1><div class="connections" aria-label="Inverter pins to battery pins">${rows}</div>${notes || ""}
      <p class="empty-note">All other pins stay empty.</p><p class="empty-note">The pin numbers count. The colours in the drawing are only an example.</p><p class="reference caption">${esc(v.caption)}</p>
      ${v.goes_into ? `<div class="port-note goes"><p>${esc(v.goes_into.text)}</p><p class="reference">${srcLink(v.goes_into)}</p></div>` : ""}
      ${v.check ? `<div class="caution check"><svg class="icon" aria-hidden="true"><use href="#i-warning"/></svg><p>${esc(v.check)}</p></div>` : ""}`;
  }

  function cuts(list) { return (list || []).filter(p => p.picture).map(p => paperFig(p)).join(""); }

  // Every kind of answer: the words on the bench, its drawing or its paper beside them, the papers below
  function answerHTML(a, v, pickedLabel) {
    const ev = evidenceOf(a, v), rn = rowNotes(a);
    if (v.kind === "no_manual" && ownOn && (v.lack || []).length) {
      const count = v.held ? v.held.models.length : 0, kind = !v.held ? "" : v.held.side === "both" ? "models" : v.held.side === "inverter" ? "an inverter" : "a battery";
      return bench(`<h1>No manual <span>for this one</span></h1><div class="nocable lead">${esc(v.text)}</div>${rn}${maybes(v)}${
        v.held ? `<p class="otherway"><a href="#" id="otherway">Or pick ${kind} we hold</a> (${count} models)</p><div id="heldwrap" hidden>${heldList(v.held)}</div>` : ""}`,
        ownBox(v), "own-grid") + ev;
    }
    if (v.kind === "not_drawn") {  // the maker rules the pair out: no cable, the maker's note beside it
      return bench(`<h1>No cable <span>for this pair</span></h1><div class="nocable lead">${esc(v.text)}</div>${rn}`, "", "own-grid") + ev;
    }
    if (v.kind === "no_manual") {
      return bench(`<h1>No manual <span>for this one</span></h1><div class="nocable lead">${esc(v.text)}</div>${rn}${maybes(v)}`, v.held ? heldList(v.held) : "", "own-grid") + ev;
    }
    if (v.kind === "held") {
      return bench(`<h1 class="cable-h">${esc(v.heading)}</h1><div class="nocable lead">${esc(v.text)}</div>${rn}<ul class="pages-held">${
        (v.pages || []).map(p => `<li><b>${esc(p.side)}</b> ${srcLink(p)}</li>`).join("")}</ul>`, "", "held") + ev;
    }
    if (v.kind === "no_port_table") {  // no right table known, so no page is shown
      return bench(`<h1 class="cable-h">${esc(v.heading)}</h1><p class="lead nocable">${esc(v.text)}</p>${rn}${askBox(v)}`, "", "held-grid") + ev;
    }
    if (v.kind === "unsure") {
      const pt = v.picture_letter_pt ? ` data-letter-pt="${esc(v.picture_letter_pt)}" data-width-pt="${esc(v.picture_width_pt)}"` : "";
      const img = v.picture ? `<div class="pan"><img src="${esc(v.picture)}" alt="${esc(v.source)}"${pt}${v.picture_letter_pt ?
        ` style="min-width:${Math.ceil(v.picture_width_pt * 9 / v.picture_letter_pt)}px"` : ""}></div>` : "";
      return bench(`<h1>We're <span>not sure</span><br>about these pins.</h1><p class="lead nocable">${esc(v.text.replace(/^We are not sure about these pins\. /, "").replace(/:$/, "."))}</p>${rn}${
        v.page_picture && v.page_picture !== v.picture ? `<p class="whole-link"><a class="action quiet" href="${esc(v.page_picture)}" target="_blank" rel="noopener">The whole page</a></p>` : ""}`,
        `<figure class="paper main-table proof unsure-cut"><div class="paper-frame">${img}</div><figcaption class="cite">${srcLink(v)}</figcaption></figure>`, "uncertain-grid") + ev;
    }
    if (v.kind === "two_layouts") {  // one port, two layouts on the paper: both pages, no button, no wire
      return bench(`<h1 class="cable-h">${esc(v.heading)}</h1><div class="nocable two-layouts lead">${esc(v.text)}</div>${rn}`,
        `<div class="cut-stack">${cuts(v.cuts)}</div>`, "uncertain-grid top") + ev;
    }
    if (v.kind === "no_saved") {  // the local copy only: no saved reply for these manuals (tools/dev_server.py)
      return bench(`<h1 class="cable-h">No saved <span>reading</span></h1><div class="nocable lead">${esc(v.text)}</div>`, "", "nowire") + ev;
    }
    if (v.kind === "choose_port" || v.kind === "choose_paper") {
      return bench(`<h1 class="cable-h">${esc(v.heading)}</h1>${rn}<div class="choose"><p class="lead">${esc(v.question)}</p>${v.options.map((o, k) =>
        `<button type="button" class="action option" data-pick="${k}">${esc(o.label)}</button>`).join("")}</div>`,
        `<div class="cut-stack">${cuts(v.cuts)}</div>`, "uncertain-grid top") + ev;
    }
    return bench(cableCopy(v, pickedLabel, rn), v.not_plug ? notPlug(v) : drawing(v), v.wires.length ? "" : "nowire") + ev;
  }

  function showAnswer(res, view, pickedLabel) {
    const a = res.answer || {}, top = a.cable_view || { kind: "no_manual", text: "No cable was read." }, v = view || top;
    showPair();
    leaveFirst();
    out.innerHTML = `<section class="fig v2">${answerHTML(a, v, pickedLabel)}</section>`;
    out.querySelectorAll("[data-pick]").forEach(btn => btn.onclick = () => {
      const o = top.options[+btn.dataset.pick];
      if (o.view) showAnswer(res, o.view, o.label);
    });
    if ($("unpick")) $("unpick").onclick = () => showAnswer(res);
    if ($("copy")) $("copy").onclick = () => {
      if (navigator.clipboard) navigator.clipboard.writeText($("askline").textContent).then(() => { $("copylabel").textContent = "Copied"; }, () => {});
    };
    wireOwn(res);
    document.querySelectorAll(".bigrow img.part").forEach(i => i.addEventListener("load", sameScale)); sameScale();
    document.querySelectorAll(".bigrow img.whole").forEach(i => i.addEventListener("load", splitRow)); splitRow();
    const draw = () => drawCable(v);
    draw(); window.onresize = draw; document.fonts && document.fonts.ready.then(draw);
    $("safety").textContent = a.verdict === "excluded" ? "Try another battery above, or ask the battery maker." : SAFE;
    $("work").textContent = a.stand_in ? `Local test: ${a.stand_in}.` : "";
  }

  // A person's file: its pictures come inside the answer (data URLs), and Chrome opens no data URL in a new tab
  document.addEventListener("click", ev => {
    const a = ev.target.closest && ev.target.closest('a[href^="data:image/"]');
    if (!a) return;
    ev.preventDefault();
    const w = window.open("", "_blank");
    fetch(a.href).then(r => r.blob()).then(b => { const u = URL.createObjectURL(b); if (w) w.location = u; else location.assign(u); });
  });

  function wireOwn(res) {
    const box = $("own");
    if ($("otherway")) $("otherway").onclick = ev => { ev.preventDefault(); $("heldwrap").hidden = !$("heldwrap").hidden; };
    if (!box || ownStep) return;
    const take = f => { if (f) addFile(res, box.dataset.side, f); };
    $("pick").onclick = () => $("ownfile").click();
    $("ownfile").onchange = () => take($("ownfile").files[0]);
    const drop = $("drop");
    drop.ondragover = ev => { ev.preventDefault(); drop.classList.add("over"); };
    drop.ondragleave = () => drop.classList.remove("over");
    drop.ondrop = ev => { ev.preventDefault(); drop.classList.remove("over"); take(ev.dataTransfer.files[0]); };
  }

  async function addFile(res, side, file) {
    ownError = null; ownStep = "Opening your file.";
    showAnswer(res);
    const s = SIDE_OF[side];
    let mod = null;
    try {
      mod = await import("./own.js");  // pdf.js and Tesseract.js load only now
      window.__ownT0 = window.__ownT0 || performance.now();
      files[s] = await mod.readFile(file, s, text => {
        ownStep = text;
        const big = document.querySelector("#drop .big"); if (big) big.textContent = text;
      });
    } catch (e) {
      const plain = mod && e instanceof mod.OwnError;
      if (!plain) console.error(e);
      ownStep = null;
      ownError = plain ? e.message : "We could not read this file. Please add another copy of the manual.";
      return showAnswer(res);
    }
    ownStep = null;
    const lack = ((res.answer || {}).cable_view || {}).lack || [];
    if (lack.some(x => !files[SIDE_OF[x]])) return showAnswer(res);  // the other side's manual next
    send(lastConfirm, { own: Object.assign({}, files) });
  }

  // The names under 8 narrow columns: a name wider than its column is left out of the row (its pin is named in the
  // paper's cut and in "pins" below); CAN-H and CAN-L always stay.
  // two shown names keep 6 px between their letters, and a CAN name always
  // stays. The row's letters step down by 0.5 px (not under 11 px) until the CAN names have room; then any other name
  // that is cut or crowds a neighbour is left out.
  const GAP = 6, MIN_PX = 11;
  const ink = n => { const r = document.createRange(); r.selectNodeContents(n);
    const b = r.getBoundingClientRect(), box = n.getBoundingClientRect();
    return { l: Math.max(b.left, box.left), r: Math.min(b.right, box.right) }; };
  function crowded(row, canOnly) {
    const shown = [...row.querySelectorAll(".pname")].filter(n => n.textContent.trim() && !n.classList.contains("gone"));
    const out = [];
    for (let i = 0; i + 1 < shown.length; i++) {
      const a = shown[i], b = shown[i + 1];
      if (b.getBoundingClientRect().left - a.getBoundingClientRect().right > 40) continue;  // not neighbours
      if (canOnly && !(a.dataset.can === "1" && b.dataset.can === "1")) continue;
      if (ink(b).l - ink(a).r < GAP) out.push([a, b]);
    }
    return out;
  }
  function dropName(row) {
    row.style.fontSize = "";
    const names = [...row.querySelectorAll(".pname")];
    const fit = () => names.forEach(n => {
      n.classList.remove("gone", "two");  // too wide: a CAN name breaks after its hyphen (CAN- / GND), any other goes
      if (n.scrollWidth > n.clientWidth + 1) n.classList.add(n.dataset.can === "1" ? "two" : "gone");
    });
    fit();
    let size = parseFloat(getComputedStyle(row).fontSize);
    while (size > MIN_PX && (crowded(row, true).length || names.some(n => n.classList.contains("two")))) {
      size -= 0.5; row.style.fontSize = size + "px"; fit();
    }
    for (let k = 0; k < 8; k++) {
      const c = crowded(row, false);
      if (!c.length) break;
      c.forEach(([a, b]) => { const out = a.dataset.can === "1" ? b : a; if (out.dataset.can !== "1") out.classList.add("gone"); });
    }
  }

  function drawCable(v) {
    if (!v.a || !$("plugs")) return;
    const used = { a: v.wires.map(w => w.a), b: v.wires.map(w => w.b) };
    $("cableart").innerHTML = cableSVG(v.wires, { label: v.wires.length ? v.caption : "Two sockets. No wire is drawn." });
    // a wired pin always shows its signal name: the paper's word, else the wire's own signal
    const named = (pins, end) => { const out = Object.assign({}, pins);
      v.wires.forEach(w => { if (!out[w[end]]) out[w[end]] = /high/i.test(w.signal) ? "CAN-H" : /low/i.test(w.signal) ? "CAN-L" : w.signal; });
      return out; };
    nameRow($("aname"), named(v.a.pins, "a")); nameRow($("bname"), named(v.b.pins, "b"));
    pinRow($("anum"), used.a); pinRow($("bnum"), used.b);
    dropName($("aname")); dropName($("bname"));
  }

  // the whole row on a computer only while its letters stay 11 px or taller; else the two
  // pieces, one under the other, as on a phone. letter_px is the letters' height in the picture (tools/cut_rows.py).
  function splitRow() {
    const fig = document.querySelector(".bigrow"), whole = fig && fig.querySelector("img.whole");
    if (!whole || !whole.naturalWidth || !+fig.dataset.letter) return;
    const shown = +fig.dataset.letter * whole.clientWidth / whole.naturalWidth;  // letter_px at its shown size
    if (!whole.clientWidth) return;
    fig.dataset.shown = shown.toFixed(1);
    if (shown < 11) fig.classList.add("split");
  }

  // the two row pieces keep one scale: each gets its share of the widest piece's width
  function sameScale() {
    const parts = [...document.querySelectorAll(".bigrow img.part")];
    if (!parts.length || parts.some(i => !i.naturalWidth)) return;
    const w = Math.max(...parts.map(i => i.naturalWidth));
    parts.forEach(i => { i.style.width = (100 * i.naturalWidth / w).toFixed(2) + "%"; });
  }

  // Paused words: why there is no live answer, and the two saved examples right there
  function pausedBox(res) {
    const ex = [...document.querySelectorAll("#ex1, #ex2")].map(b =>
      `<button type="button" class="example paused-ex" data-open="${esc(b.dataset.example)}">${b.querySelector("span").outerHTML}</button>`).join("");
    out.innerHTML = `<section class="state error" role="alert"><div class="wrap state-in"><div>
      <p class="state-text">${esc(window.pausedWords(res))}</p><div class="paused-examples">${ex}</div>
      <button type="button" class="action" id="again">Back to the start</button></div></div></section>`;
    $("again").onclick = () => { showFirst(); $("ib").focus(); };
  }

  // a box left empty: the message stands under the four boxes, which keep what was typed
  function askError() {
    showFirst();
    const e = $("askerr");
    e.textContent = "Type the brand and the model of both boxes.";
    e.hidden = false;
    const empty = ["ib", "im", "bb", "bm"].find(i => !$(i).value.trim());
    if (empty) $(empty).focus({ preventScroll: true });
    e.scrollIntoView({ block: "center" });  // on a phone the message stood under the screen, so the button looked dead
  }

  function showOther(res) {
    if (res.mode === "paused") return pausedBox(res);
    if (res.state === "bad_ask") return askError();
    stateBox("error", res.why || "Something went wrong. Please try again.", true);
  }

  function render(res, fromHistory) {
    if (!fromHistory) step({ res, ask: JSON.parse(JSON.stringify(ask)), refused: refused.slice() });
    leaveFirst();
    ownOn = res.own_manual === true;
    if (res.state === "own_refused" || res.state === "own_off") {  // the host refused the pages: back to the file box
      files = {}; ownError = res.why || "We could not read this file. Please add another copy of the manual.";
      return lastRes ? showAnswer(lastRes) : showOther(res);
    }
    if (res.state === "answer" || (res.mode === "saved" && res.answer)) lastRes = res;
    if (res.mode === "saved" && res.answer && !res.state) res = Object.assign({ state: "answer" }, res);
    if (res.state === "check_names") return showNames(res);
    if (res.state === "confirm_name") return showConfirm(res);
    if (res.state === "not_found") return showNotFound(res);
    if (res.state === "answer") return showAnswer(res);
    return showOther(res);
  }

  async function send(confirm, extra) {
    $("go").disabled = true;
    leaveFirst(); showPair();
    lastConfirm = confirm;
    if (!extra) { files = {}; ownError = null; }
    stateBox("loading", extra ? "Reading your file's pages and the other manual. This takes up to a minute."
      : confirm ? "Reading the row and the two manuals. This takes up to a minute." : "Looking for your inverter in the makers' lists.");
    try {
      const r = await fetch(API, { method: "POST", headers: apiHeaders(),
        body: JSON.stringify(Object.assign({}, ask, confirm ? { confirm } : {}, extra || {})) });
      const res = await r.json();
      if (extra) window.__ownAnswerT = performance.now();
      render(res);
    } catch (e) {
      pausedBox({ why: "no_answer" });
    } finally { $("go").disabled = false; }
  }

  // "Did you mean ...?" and the held models: the tapped model goes into its boxes, and the form is sent again
  document.addEventListener("click", ev => {
    const b = ev.target.closest("button.maybe, button.held"); if (!b) return;
    const inv = b.dataset.side === "inverter";
    if (b.dataset.brand) $(inv ? "ib" : "bb").value = b.dataset.brand;
    $(inv ? "im" : "bm").value = b.dataset.model;
    $("ask").requestSubmit();
  });

  $("ask").onsubmit = ev => {
    ev.preventDefault();
    ask = { inverter: { brand: $("ib").value.trim(), model: $("im").value.trim() },
            battery: { brand: $("bb").value.trim(), model: $("bm").value.trim() } };
    refused = [];
    if (!ask.inverter.brand || !ask.inverter.model || !ask.battery.brand || !ask.battery.model) return askError();
    $("askerr").hidden = true;
    $("pairline").classList.add("hidden");
    send(null);
  };

  // The two finished examples: saved answers, no AI call. While cables are held the page opens the held copy.
  async function openExample(name) {
    await ready;
    leaveFirst(); $("askwrap").classList.add("hidden"); stateBox("loading", "Opening a finished answer.");
    try {
      const res = await (await fetch(shown ? `examples/${name}.json` : `examples/${name}.held.json`)).json();
      ask = res.ask;
      $("ib").value = ask.inverter.brand; $("im").value = ask.inverter.model; $("bb").value = ask.battery.brand; $("bm").value = ask.battery.model;
      render(res);
      // paused words: an example always says that it is a saved answer, for its own pair
      out.insertAdjacentHTML("afterbegin", `<section class="saved-note"><div class="wrap"><p>A saved example: the answer for ${
        esc(ask.inverter.brand + " " + ask.inverter.model)} and ${esc(ask.battery.brand + " " + ask.battery.model)}, read earlier. It is not a new reading.</p></div></section>`);
    } catch (e) { stateBox("error", "This finished answer did not open. Please try again.", true); }
  }
  document.querySelectorAll("[data-example]").forEach(btn => btn.onclick = () => openExample(btn.dataset.example));
  out.addEventListener("click", ev => { const b = ev.target.closest("[data-open]"); if (b) openExample(b.dataset.open); });
  ready.then(() => { if (!shown) for (const [k, t] of Object.entries(EX_HELD)) {
    const b = document.querySelector(`[data-example="${k}"] small`); if (b) b.textContent = t; } });
  window.showFirst = showFirst;
  // for the picture tools (tools/shoot_look.py): show a saved reply as the page would show it, with no call
  window.CP_TEST = { render: (res, pair) => { ask = pair || res.ask || ask; ownOn = res.own_manual === true; render(res); },
                     state: (cls, text, again) => { leaveFirst(); $("askwrap").classList.add("hidden"); stateBox(cls, text, again); } };

  // a link can carry the pair: ?ib=Growatt&im=SPF%205000%20ES&bb=Pylontech&bm=US5000
  const q = new URLSearchParams(location.search);
  if (["ib", "im", "bb", "bm"].every(k => q.get(k))) {
    ["ib", "im", "bb", "bm"].forEach(k => { $(k).value = q.get(k); });
    $("ask").requestSubmit();
  }
})();
