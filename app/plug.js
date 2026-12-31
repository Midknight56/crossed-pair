// Two 8 pin sockets and the wires between them, as one SVG.
// Drawn from data: any wire from pin 1 to 8 on the inverter to pin 1 to 8 on the battery.
// One wire keeps ONE colour from end to end: the T568B colour of its pin on the inverter side. Pins run 1 to 8 from
// left to right. Each wire group carries data-from and data-to (the pins), so a test reads the drawing back.
(function () {
  // T568B: 1 white/orange, 2 orange, 3 white/green, 4 blue, 5 white/blue, 6 green, 7 white/brown, 8 brown.
  // Orange and brown are kept far apart.
  const COLOUR = { o: "#F7861F", g: "#2B9A57", b: "#2A6BC4", n: "#6B3A1C" };
  const T568B = { 1: ["o", true], 2: ["o", false], 3: ["g", true], 4: ["b", false], 5: ["b", true], 6: ["g", false],
                  7: ["n", true], 8: ["n", false] };
  window.wireColour = pin => ({ colour: COLOUR[T568B[pin][0]], striped: T568B[pin][1] });

  const X = pin => 28 + (pin - 1) * 40;  // the centre of a pin; the HTML number rows use the same 8 columns
  let made = 0;

  function materials(id) {
    return `<defs>
      <linearGradient id="${id}-shell" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f1f6f8"/><stop offset=".08" stop-color="#c8d8e0"/><stop offset=".24" stop-color="#9bb2c0"/><stop offset=".69" stop-color="#6a8798"/><stop offset=".88" stop-color="#bbced9"/><stop offset="1" stop-color="#5c7889"/></linearGradient>
      <linearGradient id="${id}-well" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#071721"/><stop offset=".18" stop-color="#162e3c"/><stop offset=".75" stop-color="#233e4c"/><stop offset="1" stop-color="#0b202d"/></linearGradient>
      <linearGradient id="${id}-brass" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#a36822"/><stop offset=".15" stop-color="#f3bb53"/><stop offset=".35" stop-color="#ffe8a3"/><stop offset=".57" stop-color="#edb14b"/><stop offset=".83" stop-color="#d08a2e"/><stop offset="1" stop-color="#91581b"/></linearGradient>
      <linearGradient id="${id}-lip" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f3fbff" stop-opacity=".85"/><stop offset=".2" stop-color="#d7e8f0" stop-opacity=".43"/><stop offset=".79" stop-color="#8eacbc" stop-opacity=".35"/><stop offset="1" stop-color="#263f4f" stop-opacity=".75"/></linearGradient>
    </defs>`;
  }

  function socketBack(id) {
    let wells = "";
    for (let pin = 1; pin <= 8; pin++) {
      wells += `<g transform="translate(${X(pin)} 0)"><rect x="-15.6" y="11" width="31.2" height="45.5" rx="4" fill="#426070" stroke="#e0ecf1" stroke-width="1.3"/>
        <rect x="-13.1" y="13" width="26.2" height="41.5" rx="3" fill="url(#${id}-well)" stroke="#0b1c26" stroke-width="1.3"/>
        <path d="M-9 17H9M-9 49H9" fill="none" stroke="#45616f" stroke-width="1.3" opacity=".72"/></g>`;
    }
    return `<path d="M2 14 12 4H324L334 14V55Q334 61 328 61H8Q2 61 2 55Z" fill="url(#${id}-shell)" stroke="#06141e" stroke-width="3"/>
      <path d="M3.5 15 13 5.5H323L332.5 15" fill="none" stroke="#f5fbff" stroke-width="1.7"/>
      <path d="M5 54V17M331 54V17" fill="none" stroke="#d7e5ec" stroke-width="2"/>${wells}`;
  }

  function socketFront(id, pins) {
    const contacts = pins.map(pin => `<g transform="translate(${X(pin)} 0)"><path d="M-10 15H10V26L7 31H-7L-10 26Z" fill="url(#${id}-brass)" stroke="#64431f" stroke-width="1.3"/>
      <path d="M-7 17H7" fill="none" stroke="#fff1c4" stroke-width="1.8"/><path d="M-7 25H7" fill="none" stroke="#9e641e" stroke-width="1.4"/></g>`).join("");
    return `${contacts}<path d="M3 46H333V55Q333 60 328 60H8Q3 60 3 55Z" fill="url(#${id}-lip)" stroke="#dceaf0" stroke-width="1"/>
      <path d="M6 47H330" fill="none" stroke="#f0f9fd" stroke-width="1.5" opacity=".95"/>
      <path d="M6 58H330" fill="none" stroke="#233e4d" stroke-width="1.7" opacity=".8"/>`;
  }

  // A straight wire bows a little; crossing wires bend at their own height (k), so two never lie on one line.
  function path(from, to, k, n) {
    const x = X(from), end = X(to);
    if (from === to) {
      const bow = (from - 4.5) * 1.15;
      return `M${x} 28V59C${x} 84 ${x + bow} 89 ${x + bow} 112S${x} 139 ${x} 165V196`;
    }
    const y = n > 1 ? 92 + (36 * k) / (n - 1) : 110;
    return `M${x} 28V58C${x} ${y} ${end} ${y + 3} ${end} 166V196`;
  }

  function wire(from, to, k, n) {
    const { colour, striped } = window.wireColour(from), d = path(from, to, k, n);
    return `<g class="wire" fill="none" stroke-linejoin="round" data-from="${from}" data-to="${to}">
      <path d="${d}" transform="translate(1.5 2)" stroke="#020c13" stroke-opacity=".55" stroke-width="25"/>
      <path d="${d}" stroke="#07121b" stroke-width="23"/>
      <path d="${d}" stroke="#e4e9e8" stroke-opacity=".65" stroke-width="21"/>
      <path d="${d}" stroke="${colour}" stroke-width="19"/>
      ${striped ? `<path d="${d}" stroke="#fffdf5" stroke-width="19" stroke-dasharray="12 12" stroke-dashoffset="3"/>` : ""}
      <path d="${d}" transform="translate(6 0)" stroke="#251609" stroke-opacity=".18" stroke-width="5"/>
      <path d="${d}" transform="translate(-5 -1)" stroke="#ffffff" stroke-opacity=".28" stroke-width="3.5"/></g>`;
  }

  // mark: {kind: "wrong" | "right", pin} draws the cross or the tick beside that battery pin's wire
  function mark(m) {
    if (!m) return "";
    const wrong = m.kind === "wrong";
    const sym = wrong ? "M-7.5 -7.5L7.5 7.5M7.5 -7.5L-7.5 7.5" : "M-9 0L-3 6L10 -7";
    return `<g transform="translate(${m.x} 140)"><circle r="21" fill="${wrong ? "#ffa08a" : "#8ce8bc"}" stroke="#0b1e2b" stroke-width="4"/>
      <path d="${sym}" fill="none" stroke="#0b1e2b" stroke-width="4.4" stroke-linecap="round" stroke-linejoin="round"/></g>`;
  }

  // wires: [{a, b}], inverter pin a to battery pin b. o.mark: see mark(). o.label: the drawing's words for a reader.
  window.cableSVG = function (wires, o) {
    o = o || {};
    const id = `plug${++made}`, ok = (wires || []).filter(w => w.a >= 1 && w.a <= 8 && w.b >= 1 && w.b <= 8);
    const crossing = ok.filter(w => w.a !== w.b).sort((p, q) => (p.a - q.a) || (p.b - q.b));
    const drawn = ok.map(w => w.a === w.b ? wire(w.a, w.b, 0, 1) : wire(w.a, w.b, crossing.indexOf(w), crossing.length)).join("");
    const flip = "translate(0 224) scale(1 -1)";
    return `<svg class="cable" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 336 224" preserveAspectRatio="xMidYMid meet" ${
      o.label ? `role="img" aria-label="${o.label}"` : 'aria-hidden="true"'} focusable="false">${materials(id)}
      <g>${socketBack(id)}</g><g transform="${flip}">${socketBack(id)}</g>${drawn}
      <g>${socketFront(id, ok.map(w => w.a))}</g><g transform="${flip}">${socketFront(id, ok.map(w => w.b))}</g>${mark(o.mark)}</svg>`;
  };

  // A small line picture of one plug as the person should hold it: clip away (so the eight contacts face the person),
  // cable down. Pin 1, on the left, is marked.
  window.pinOneIcon = function () {
    const strips = [0, 1, 2, 3, 4, 5, 6, 7].map(i => `<rect x="${7.6 + i * 4.4}" y="19" width="2.8" height="10" rx=".6"${
      i ? ' fill="currentColor"' : ' class="one"'}/>`).join("");
    return `<svg class="pin-one-icon" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 64" aria-hidden="true" focusable="false">
      <text x="9" y="13" text-anchor="middle" font-size="14" font-weight="700" fill="currentColor">1</text>
      <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><rect x="4" y="16" width="40" height="27" rx="3"/>
      <path d="M17 43V63M31 43V63"/></g>${strips}</svg>`;
  };

  // The row of pin numbers 1 to 8 above or below a socket; the pins in `active` stand out (yellow, and bold).
  window.pinRow = function (el, active) {
    const on = new Set((active || []).map(Number));
    el.innerHTML = [1, 2, 3, 4, 5, 6, 7, 8].map(p => {
      const a = on.has(p), first = a && !on.has(p - 1), last = a && !on.has(p + 1);
      return `<span${a ? ` class="active${first ? " first" : ""}${last ? " last" : ""}"` : ""}>${p}</span>`;
    }).join("");
  };

  // The row of names the paper prints for each pin (CAN-H, 485-A ...), under or over the numbers.
  window.nameRow = function (el, names) {
    el.innerHTML = [1, 2, 3, 4, 5, 6, 7, 8].map(p => {
      const t = (names || {})[p] || "";
      return `<span class="pname${/^CAN/i.test(t) ? " can" : ""}"${/^CAN/i.test(t) ? ' data-can="1"' : ""}${t ? ` title="Pin ${p}: ${t.replace(/"/g, "&quot;")}"` : ""}>${
        t.replace(/&/g, "&amp;").replace(/</g, "&lt;")}</span>`;
    }).join("");
  };
})();
