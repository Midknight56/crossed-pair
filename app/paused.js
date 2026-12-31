// Paused words: why there is no live answer, in plain words. The opening date comes from the
// server's reply ("opens", from its PUBLIC_FIRST_DAY setting), never from the page. Node reads it in the tests.
(function (root) {
  const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                  "November", "December"];
  function day(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ""));
    return m && +m[2] >= 1 && +m[2] <= 12 ? `${+m[3]} ${MONTHS[+m[2] - 1]} ${m[1]}` : null;
  }
  function pausedWords(res) {
    const why = res && res.why;
    if (why === "public_not_open" && day(res.opens)) return `Live answers open on ${day(res.opens)}. Until then, look at a saved example.`;
    if (why === "day_cap") return "Today's free live answers are used up. New ones come tomorrow. Until then, look at a saved example.";
    const own = {  // each reason of the server (engine/serve.py) with its own true sentence
      public_not_open: "Live answers for everyone are not open yet. Until then, look at a saved example.",
      public_closed: "The days of live answers for everyone have ended. Look at a saved example.",
      spend_cap: "The money set aside for live answers for everyone is used up. Look at a saved example.",
      judge_share_spent: "The money set aside for the judges' live answers is used up. Look at a saved example.",
      hard_stop: "Live answers stopped: the free credit for this app is used up. Look at a saved example.",
      visitor_limit: "You had 5 live answers in the last hour, the most for one visitor. Try again later, or look at a saved example.",
      credit_end: "The free credit for live answers has ended. Look at a saved example.",
      no_key: "This copy has no key for the model, so it gives no live answers. Look at a saved example.",
      busy: "Another live answer is running now. Try again in a minute, or look at a saved example.",
      live_error: "The model did not answer. Try again, or look at a saved example.",
      ledger_fault: "The count of money spent cannot be read now, so live answers wait. Look at a saved example.",
    };
    if (Object.prototype.hasOwnProperty.call(own, why)) return own[why];
    return "Live answers are off now. Look at a saved example.";
  }
  root.pausedWords = pausedWords;
  if (typeof module !== "undefined") module.exports = { pausedWords };
})(typeof window !== "undefined" ? window : globalThis);
