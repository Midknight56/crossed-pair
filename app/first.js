// The first screen's two drawings, from data with plug.js (one true pair).
// Victron VE.Can to CAN-bus BMS cables manual, page 2: pin 7 CAN-H, pin 8 CAN-L. Deye SE-G5.1 Pro-B manual p10, PCS port: 4 CANH, 5 CANL, 7 485-A, 8 485-B.
// The shop cable runs straight: the inverter's data on pins 7 and 8 lands on the battery's 485 pins (a cross marks it).
(function () {
  const $ = i => document.getElementById(i);
  const straight = [1, 2, 3, 4, 5, 6, 7, 8].map(n => ({ a: n, b: n })), crossed = [{ a: 7, b: 4 }, { a: 8, b: 5 }];
  const LA = { 7: "CAN-H", 8: "CAN-L" }, LB = { 4: "CAN-H", 5: "CAN-L", 7: "485-A", 8: "485-B" };

  function draw() {
    if (!$("p1")) return;
    $("p1").innerHTML = cableSVG(straight, { mark: { kind: "wrong", x: 290 } });
    $("p2").innerHTML = cableSVG(crossed, { mark: { kind: "right", x: 177 } });
    pinRow($("s1a"), [7, 8]); pinRow($("s2a"), [7, 8]);
    pinRow($("s1b"), [4, 5]); pinRow($("s2b"), [4, 5]);
  }
  window.drawFirst = draw;
  window.FIRST_PINS = { a: LA, b: LB };
  draw();
})();
