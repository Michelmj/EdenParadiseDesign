"use strict";

/* ---------- Testimonial slider ---------- */
const slides = $$(".slide");
const dotsBox = $("#dots");
let current = 0, autoTimer;
slides.forEach((_, i) => {
  const d = document.createElement("button");
  d.className = "dot";
  d.setAttribute("aria-label", "Show testimonial " + (i + 1));
  d.addEventListener("click", () => { goSlide(i); restartAuto(); });
  dotsBox.appendChild(d);
});
function goSlide(n) {
  current = (n + slides.length) % slides.length;
  slides.forEach((s, i) => s.classList.toggle("active", i === current));
  $$(".dot").forEach((d, i) => d.classList.toggle("active", i === current));
}
function restartAuto() {
  clearInterval(autoTimer);
  autoTimer = setInterval(() => goSlide(current + 1), 6000);
}
$("#prevSlide").addEventListener("click", () => { goSlide(current - 1); restartAuto(); });
$("#nextSlide").addEventListener("click", () => { goSlide(current + 1); restartAuto(); });
goSlide(0);
restartAuto();

