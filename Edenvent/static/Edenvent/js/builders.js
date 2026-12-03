"use strict";

/* ---------- Builders: sub-tabs ---------- */
$$(".subtab").forEach((b) => {
  b.addEventListener("click", () => {
    $$(".subtab").forEach((x) => { x.classList.toggle("active", x === b); x.setAttribute("aria-selected", x === b); });
    $$(".subpanel").forEach((p) => p.classList.toggle("active", p.id === b.dataset.sub));
  });
});

/* Print only one element */
function printElement(el) {
  el.classList.add("print-target");
  document.body.classList.add("printing");
  const cleanup = () => {
    el.classList.remove("print-target");
    document.body.classList.remove("printing");
    window.removeEventListener("afterprint", cleanup);
  };
  window.addEventListener("afterprint", cleanup);
  window.print();
}


/* ---------- Contract builder ---------- */
const cIds = ["cCompany", "cClient", "cType", "cDate", "cVenue", "cGuests", "cFee", "cDeposit", "cCancel", "cState"];
const cEl = Object.fromEntries(cIds.map((id) => [id, $("#" + id)]));

function contractText() {
  const v = (id, fallback) => cEl[id].value.trim() || fallback;
  const fee = parseFloat(cEl.cFee.value) || 0;
  const depPct = Math.min(Math.max(parseFloat(cEl.cDeposit.value) || 0, 0), 100);
  const deposit = fee * depPct / 100;
  const dateRaw = cEl.cDate.value;
  const date = dateRaw
    ? new Date(dateRaw + "T12:00:00").toLocaleDateString("en-US", { year: "numeric", month: "long", day: "numeric" })
    : "[EVENT DATE]";
  const today = new Date().toLocaleDateString("en-US", { year: "numeric", month: "long", day: "numeric" });

  return `EVENT PLANNING SERVICES AGREEMENT

This Agreement is made on ${today} between ${v("cCompany", "[COMPANY NAME]")} ("Planner") and ${v("cClient", "[CLIENT NAME]")} ("Client").

1. SERVICES
Planner will provide event planning and coordination services for the following event:
  Event type: ${v("cType", "[EVENT TYPE]")}
  Date: ${date}
  Location: ${v("cVenue", "[VENUE]")}
  Estimated guests: ${v("cGuests", "[GUEST COUNT]")}

2. FEES AND PAYMENT
The total fee for the services is ${money(fee)}. A non-refundable retainer (except as stated in Section 3) of ${money(deposit)} (${depPct}%) is due on signing to reserve the date. The remaining balance of ${money(fee - deposit)} is due no later than 14 days before the event. Third-party vendor costs are not included unless stated in writing.

3. CANCELLATION AND CHANGES
If Client cancels at least ${v("cCancel", "60")} days before the event date, Client will receive a refund of amounts paid, less the retainer and any non-recoverable costs already incurred. Cancellations made later than that are not refundable. Date changes are subject to Planner's availability.

4. CLIENT RESPONSIBILITIES
Client will provide timely decisions, accurate guest counts and approvals, and will make payments on schedule.

5. VENDORS
Planner may recommend and coordinate vendors. Vendors are independent contractors and are responsible for their own services. Client agrees to sign any vendor contracts directly unless otherwise agreed in writing.

6. LIABILITY
Planner is not liable for events beyond reasonable control (including severe weather, venue closure, illness or vendor default). Planner's total liability is limited to the fees paid under this Agreement.

7. FORCE MAJEURE
Neither party is liable for failure to perform due to events outside its reasonable control. The parties will work in good faith to reschedule.

8. GOVERNING LAW
This Agreement is governed by the laws of ${v("cState", "[STATE / REGION]")}.

9. ENTIRE AGREEMENT
This is the entire agreement between the parties and may only be changed in writing signed by both.

SIGNATURES

Planner: ______________________   Date: ____________
         ${v("cCompany", "[COMPANY NAME]")}

Client:  ______________________   Date: ____________
         ${v("cClient", "[CLIENT NAME]")}`;
}
function renderContract() { $("#contractOut").textContent = contractText(); }
cIds.forEach((id) => cEl[id].addEventListener("input", renderContract));
renderContract();

function flash(msg) {
  const box = $("#cMsg");
  box.textContent = msg;
  box.hidden = false;
  setTimeout(() => { box.hidden = true; }, 2500);
}
$("#cCopy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(contractText());
    flash("Contract copied to clipboard.");
  } catch (e) {
    const range = document.createRange();
    range.selectNodeContents($("#contractOut"));
    const sel = getSelection(); sel.removeAllRanges(); sel.addRange(range);
    flash("Text selected. Press Ctrl+C (or Cmd+C) to copy.");
  }
});
$("#cDownload").addEventListener("click", () => {
  const blob = new Blob([contractText()], { type: "text/plain" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  const client = (cEl.cClient.value.trim() || "client").replace(/[^a-z0-9]+/gi, "-").toLowerCase();
  a.download = `event-contract-${client}.txt`;
  a.click();
  URL.revokeObjectURL(a.href);
});
$("#cPrint").addEventListener("click", () => printElement($("#contractOut")));


/* ---------- Permit & admin checklist ---------- */
const defaultPermits = [
  "Venue contract signed",
  "Event / special-use permit (city or county)",
  "Liquor license or temporary alcohol permit",
  "Food handler / caterer license confirmed",
  "Certificate of insurance from venue and vendors",
  "Event liability insurance",
  "Fire marshal / occupancy approval",
  "Noise or amplified-sound permit",
  "Street closure or parking permit",
  "Music licensing (ASCAP / BMI) if required",
  "Signed vendor contracts on file",
  "Client contract and deposit received",
];
let permits = store("eden_permits") || defaultPermits.map((t) => ({ t, d: false }));
const permitList = $("#permitList");

function renderPermits() {
  permitList.innerHTML = "";
  permits.forEach((p, i) => {
    const li = document.createElement("li");
    li.className = p.d ? "done" : "";
    const cb = document.createElement("input");
    cb.type = "checkbox"; cb.checked = p.d; cb.id = "permit" + i;
    cb.addEventListener("change", () => { p.d = cb.checked; save(); });
    const label = document.createElement("span");
    const lab = document.createElement("label");
    lab.htmlFor = cb.id; lab.textContent = p.t; lab.style.margin = 0; lab.style.fontWeight = 400; lab.style.cursor = "pointer";
    label.appendChild(lab);
    const rm = document.createElement("button");
    rm.className = "remove"; rm.textContent = "×"; rm.setAttribute("aria-label", "Remove " + p.t);
    rm.addEventListener("click", () => { permits.splice(i, 1); save(); });
    li.append(cb, label, rm);
    permitList.appendChild(li);
  });
  const done = permits.filter((p) => p.d).length;
  const pct = permits.length ? Math.round((done / permits.length) * 100) : 0;
  $("#permitBar").style.width = pct + "%";
  $("#permitText").textContent = `${done} of ${permits.length} complete (${pct}%)`;
}
function save() { store("eden_permits", permits); renderPermits(); }
function addPermit() {
  const input = $("#permitNew");
  const t = input.value.trim();
  if (!t) return;
  permits.push({ t, d: false });
  input.value = "";
  save();
}
$("#permitAdd").addEventListener("click", addPermit);
$("#permitNew").addEventListener("keydown", (e) => { if (e.key === "Enter") addPermit(); });
$("#permitReset").addEventListener("click", () => {
  if (confirm("Reset the checklist to the default items?")) {
    permits = defaultPermits.map((t) => ({ t, d: false }));
    save();
  }
});
renderPermits();


/* ---------- Quote / invoice builder ---------- */
let items = [
  { d: "Event planning & coordination", q: 1, p: 2500 },
  { d: "Decor & florals styling", q: 1, p: 900 },
];
const qItems = $("#qItems");

function renderItemRows() {
  qItems.innerHTML = "";
  items.forEach((it, i) => {
    const row = document.createElement("div");
    row.className = "item-row";
    const d = document.createElement("input"); d.type = "text"; d.value = it.d; d.placeholder = "Description"; d.setAttribute("aria-label", "Description");
    const q = document.createElement("input"); q.type = "number"; q.min = 0; q.value = it.q; q.setAttribute("aria-label", "Quantity");
    const p = document.createElement("input"); p.type = "number"; p.min = 0; p.step = "0.01"; p.value = it.p; p.setAttribute("aria-label", "Price");
    const x = document.createElement("button"); x.textContent = "×"; x.setAttribute("aria-label", "Remove line");
    d.addEventListener("input", () => { it.d = d.value; renderQuote(); });
    q.addEventListener("input", () => { it.q = parseFloat(q.value) || 0; renderQuote(); });
    p.addEventListener("input", () => { it.p = parseFloat(p.value) || 0; renderQuote(); });
    x.addEventListener("click", () => { items.splice(i, 1); renderItemRows(); renderQuote(); });
    row.append(d, q, p, x);
    qItems.appendChild(row);
  });
}

function renderQuote() {
  const taxPct = parseFloat($("#qTax").value) || 0;
  const depPct = Math.min(Math.max(parseFloat($("#qDep").value) || 0, 0), 100);
  const subtotal = items.reduce((s, it) => s + it.q * it.p, 0);
  const tax = subtotal * taxPct / 100;
  const total = subtotal + tax;
  const deposit = total * depPct / 100;
  const client = $("#qClient").value.trim() || "Client name";
  const num = $("#qNum").value.trim() || "Q-001";
  const today = new Date().toLocaleDateString("en-US", { year: "numeric", month: "long", day: "numeric" });

  const rows = items.map((it) =>
    `<tr><td>${escapeHTML(it.d || "(no description)")}</td><td class="num">${it.q}</td><td class="num">${money(it.p)}</td><td class="num">${money(it.q * it.p)}</td></tr>`
  ).join("");

  $("#quoteOut").innerHTML = `
    <h4>Eden Paradise Events</h4>
    <div>Quote ${escapeHTML(num)} &middot; ${today}</div>
    <div>Prepared for: <strong>${escapeHTML(client)}</strong></div>
    <table>
      <thead><tr><th>Item</th><th class="num">Qty</th><th class="num">Price</th><th class="num">Total</th></tr></thead>
      <tbody>${rows}</tbody>
      <tfoot>
        <tr><td colspan="3" class="num">Subtotal</td><td class="num">${money(subtotal)}</td></tr>
        <tr><td colspan="3" class="num">Tax (${taxPct}%)</td><td class="num">${money(tax)}</td></tr>
        <tr class="grand"><td colspan="3" class="num">Total</td><td class="num">${money(total)}</td></tr>
        <tr><td colspan="3" class="num">Deposit due now (${depPct}%)</td><td class="num">${money(deposit)}</td></tr>
        <tr><td colspan="3" class="num">Balance</td><td class="num">${money(total - deposit)}</td></tr>
      </tfoot>
    </table>
    <div>This quote is valid for 30 days. A deposit is required to reserve your date.</div>`;
}
["qTax", "qDep", "qClient", "qNum"].forEach((id) => $("#" + id).addEventListener("input", renderQuote));
$("#qAddItem").addEventListener("click", () => {
  items.push({ d: "", q: 1, p: 0 });
  renderItemRows();
  renderQuote();
  const inputs = $$("#qItems .item-row input[type=text]");
  inputs[inputs.length - 1].focus();
});
$("#qPrint").addEventListener("click", () => printElement($("#quoteOut")));
renderItemRows();
renderQuote();

