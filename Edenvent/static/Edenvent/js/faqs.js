"use strict";

/* ---------- FAQ: one open at a time ---------- */
$$("#faqList details").forEach((d) => {
  d.addEventListener("toggle", () => {
    if (d.open) $$("#faqList details").forEach((o) => { if (o !== d) o.open = false; });
  });
});

