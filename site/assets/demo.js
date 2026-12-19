/* Demo page: the drill buttons and the operator box choose which recording the dashboard frame plays. */
(function () {
  "use strict";
  var frame = document.getElementById("app"), full = document.getElementById("full"), op = document.getElementById("op");
  var label = document.getElementById("frame-label");
  var chips = document.querySelectorAll("#chips [data-scen]");
  if (!frame || !op) return;
  var scen = "frozen_screen";

  function go() {
    var url = "demo/app.html?scenario=" + encodeURIComponent(scen) + (op.checked ? "&op=1" : "");
    // A deliberate choice should take effect even when the dashboard is below the fold.
    frame.loading = "eager";
    frame.src = url;
    full.href = url;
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

  // Size the frame to the dashboard inside it, so the dashboard never scrolls on its own: the page just scrolls,
  // and the mouse wheel is never caught by the frame. (Same origin, so the page may measure it.)
  var watching = null, timer = 0, raf = 0, lastH = 0;
  function measure() {
    timer = 0; raf = 0;
    try {
      var body = frame.contentDocument && frame.contentDocument.body;
      if (!body) return;
      var h = Math.max(640, Math.ceil(body.scrollHeight) + 2);
      if (Math.abs(h - lastH) > 6) { lastH = h; frame.style.height = h + "px"; }
    } catch (e) { /* if it cannot be measured, the stylesheet's height stays */ }
  }
  // Batch ResizeObserver ticks across a short debounce + rAF so resizing never triggers observer loop warnings.
  function fit() {
    if (timer) window.clearTimeout(timer);
    timer = window.setTimeout(function () {
      timer = 0;
      if (!raf) raf = window.requestAnimationFrame(measure);
    }, 48);
  }
  frame.addEventListener("load", function () {
    lastH = 0;
    measure();
    try {
      if (watching) watching.disconnect();
      if ("ResizeObserver" in window) { watching = new ResizeObserver(fit); watching.observe(frame.contentDocument.body); }
    } catch (e) { /* no observer: the height set at load stays */ }
  });
})();
