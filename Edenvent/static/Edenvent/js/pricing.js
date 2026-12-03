"use strict";

/* ---------- Pricing estimator ---------- */
const estType = $("#estType"), estGuests = $("#estGuests"), estLevel = $("#estLevel");
function updateEstimate() {
  const guests = +estGuests.value;
  $("#estGuestsLabel").textContent = guests;
  const base = 400 + guests * 12;
  const total = base * parseFloat(estType.value) * parseFloat(estLevel.value);
  $("#estResult").textContent = "$" + (Math.round(total / 10) * 10).toLocaleString("en-US");
}
[estType, estGuests, estLevel].forEach((el) => el.addEventListener("input", updateEstimate));
updateEstimate();

