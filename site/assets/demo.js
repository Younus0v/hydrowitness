/* Demo page: scenario chips and operator toggle switch the embedded HydroWitness sandbox cleanly. */
(function () {
  "use strict";
  var frame = document.getElementById("app"), full = document.getElementById("full"), fullMobile = document.getElementById("full-mobile"), op = document.getElementById("op");
  var label = document.getElementById("frame-label");
  var chips = document.querySelectorAll("#chips [data-scen]");
  if (!frame || !op) return;
  var scen = "frozen_screen";

  function go() {
    var url = "demo/app.html?scenario=" + encodeURIComponent(scen) + (op.checked ? "&op=1" : "");
    frame.loading = "eager";
    frame.src = url;
    if (full) full.href = url;
    if (fullMobile) fullMobile.href = url;
    Array.prototype.forEach.call(chips, function (b) {
      var active = b.getAttribute("data-scen") === scen;
      b.setAttribute("aria-pressed", String(active));
      if (active && label) label.textContent = b.textContent + (op.checked ? " (+ scripted operator)" : "");
    });
  }
  Array.prototype.forEach.call(chips, function (b) {
    b.addEventListener("click", function () { scen = b.getAttribute("data-scen"); go(); });
  });
  op.addEventListener("change", go);
})();
