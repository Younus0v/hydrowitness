/* Interactive Projection & Elevation-Margin Explorer on how-it-works.html.
 * Zero external requests; reads build-time sensitivity figures from data-* attributes. */
(function () {
  "use strict";
  var root = document.getElementById("explorer");
  if (!root) return;

  // Part 1: Pump count vs Sensaphone Sentinel year-1 benchmark
  var slider = document.getElementById("exp-pumps");
  var pumpBadge = document.getElementById("exp-pumps-val");
  var hwAmt = document.getElementById("exp-hw-amt");
  var hwBar = document.getElementById("exp-hw-bar");
  var dialBar = document.getElementById("exp-dial-bar");
  var pcardNote = document.getElementById("exp-pcard");
  var NODE_PRICE = 299;
  var DIALER_YR1 = 1916.35; // $1,616.95 hardware + $299.40/yr cellular plan (USABlueBook / Sensaphone sheet)

  function updateCost() {
    if (!slider) return;
    var n = Math.max(1, Math.min(6, parseInt(slider.value, 10) || 2));
    var total = n * NODE_PRICE;
    var maxRef = Math.max(DIALER_YR1, 6 * NODE_PRICE);
    if (pumpBadge) pumpBadge.textContent = n + (n === 1 ? " pump" : " pumps");
    if (hwAmt) hwAmt.textContent = "$" + total.toLocaleString("en-US");
    if (hwBar) hwBar.style.width = Math.max(8, Math.round((total / maxRef) * 100)) + "%";
    if (dialBar) dialBar.style.width = Math.round((DIALER_YR1 / maxRef) * 100) + "%";
    if (pcardNote) {
      if (total <= 1000) {
        pcardNote.textContent = "At $" + total.toLocaleString("en-US") + " proposed (" + n + " × $299, open-source core free), total sits below even the strictest $1,000 municipal micro-purchase threshold we checked.";
      } else {
        pcardNote.textContent = "At $" + total.toLocaleString("en-US") + " proposed (" + n + " × $299, open-source core free), total sits well below validated $10,000–$15,000 superintendent approval limits" + (total < DIALER_YR1 ? " and saves $" + Math.round(DIALER_YR1 - total).toLocaleString("en-US") + " vs. a Sensaphone Sentinel's first year." : ".");
      }
    }
  }
  if (slider) {
    slider.addEventListener("input", updateCost);
    updateCost();
  }

  // Part 2: Elevation setup allowance selector (data baked from results/sensitivity.json)
  var btns = root.querySelectorAll("[data-allow]");
  var rateEl = document.getElementById("exp-rate");
  var minEl = document.getElementById("exp-min");
  var rateBar = document.getElementById("exp-rate-bar");
  var allowNote = document.getElementById("exp-allow-note");

  function selectAllowance(btn) {
    Array.prototype.forEach.call(btns, function (b) { b.setAttribute("aria-pressed", String(b === btn)); });
    var ft = btn.getAttribute("data-allow");
    var pct = parseFloat(btn.getAttribute("data-rate") || "0");
    var mins = parseFloat(btn.getAttribute("data-min") || "0");
    var k = btn.getAttribute("data-k") || "0";
    var n = btn.getAttribute("data-n") || "4000";
    if (rateEl) rateEl.textContent = pct.toFixed(1) + "%";
    if (minEl) {
      var h = Math.floor(mins / 60), m = Math.round(mins % 60);
      minEl.textContent = h + " h " + (m < 10 ? "0" : "") + m + " m";
    }
    if (rateBar) rateBar.style.width = Math.max(4, Math.min(100, Math.round((pct / 12) * 100))) + "%";
    if (allowNote) {
      allowNote.textContent = "With a " + ft + " ft setup allowance in our 4,000-trial Monte Carlo simulation, " + k + " of " + Number(n).toLocaleString("en-US") +
        " noisy-survey sites (" + pct.toFixed(1) + "%) started optimistic, trading margin down to " + Math.round(mins) + " min displayed worst-case.";
    }
  }
  Array.prototype.forEach.call(btns, function (b) {
    b.addEventListener("click", function () { selectAllowance(b); });
  });

  // Part 3: 3-year unit-economics scenario toggle (baked from results/financial_model.json)
  var finBtns = root.querySelectorAll("[data-fin]");
  var saasBox = document.getElementById("exp-saas");
  var finSites = document.getElementById("fin-sites");
  var finRev = document.getElementById("fin-rev");
  var finNet = document.getElementById("fin-net");
  var finBe = document.getElementById("fin-be");
  var finNote = document.getElementById("fin-note");
  var activeFin = root.querySelector('[data-fin][aria-pressed="true"]') || finBtns[0];

  function fmtMoney(n, signed) {
    var abs = "$" + Math.abs(Math.round(n)).toLocaleString("en-US");
    if (!signed) return n < 0 ? "-" + abs : abs;
    return (n >= 0 ? "+" : "-") + abs;
  }
  function renderFin() {
    if (!activeFin) return;
    Array.prototype.forEach.call(finBtns, function (b) { b.setAttribute("aria-pressed", String(b === activeFin)); });
    var withSaas = !saasBox || saasBox.checked;
    var sites = activeFin.getAttribute("data-sites") || "120";
    var rev = Number(activeFin.getAttribute(withSaas ? "data-rev" : "data-hw-rev") || "0");
    var net = Number(activeFin.getAttribute(withSaas ? "data-net" : "data-hw-net") || "0");
    var cash = Number(activeFin.getAttribute(withSaas ? "data-cash" : "data-hw-cash") || "0");
    var be = activeFin.getAttribute(withSaas ? "data-be" : "data-hw-be");
    var startup = Number(activeFin.getAttribute("data-startup") || "7500");
    var label = activeFin.textContent || "Base";
    if (finSites) finSites.textContent = sites + " sites";
    if (finRev) finRev.textContent = fmtMoney(rev, false);
    if (finNet) finNet.textContent = fmtMoney(net, true);
    if (finBe) finBe.textContent = be ? "Year " + be : "> 3 years";
    if (finNote) {
      var modeTxt = withSaas ? "open-core (2 nodes/site at $299, 45% Pro SaaS attach, state RWAs)" : "hardware-only (2 nodes/site at $299, $0 Pro SaaS, $0 RWA)";
      finNote.textContent = label + " — " + modeTxt + ": Year-3 revenue " + fmtMoney(rev, false) + ", operating net " + fmtMoney(net, true) +
        ", cumulative 3-year cash " + fmtMoney(cash, true) + " after $" + Math.round(startup).toLocaleString("en-US") + " seed capital (labelled assumptions, not a forecast).";
    }
  }
  Array.prototype.forEach.call(finBtns, function (b) {
    b.addEventListener("click", function () { activeFin = b; renderFin(); });
  });
  if (saasBox) saasBox.addEventListener("change", renderFin);
  if (activeFin) renderFin();
})();
