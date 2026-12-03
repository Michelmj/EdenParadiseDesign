"use strict";

/* ---------- Home counters ---------- */
let counted = false;
function runCounters() {
  if (counted) return;
  counted = true;
  $$("[data-count]").forEach((el) => {
    const target = +el.dataset.count;
    const start = performance.now();
    const dur = 1200;
    (function tick(now) {
      const p = Math.min((now - start) / dur, 1);
      el.textContent = Math.round(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(tick);
    })(start);
  });
}


runCounters();
