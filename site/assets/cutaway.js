/* Reveal the ray-traced layers on approach. Once a visitor touches the
   range control, its value belongs to them for the rest of the visit. */
(function () {
  "use strict";
  const holder = document.querySelector(".cutaway-art");
  const range = document.getElementById("assembly");
  const canvas = holder.querySelector("canvas");
  const poster = holder.querySelector("img");
  const ctx = canvas.getContext("2d");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  if (!ctx) return;
  const sheet = new Image();
  const closed = new Image();
  let manual = false;
  let prev = -1;
  let queued = false;
  function show(step) {
    if (step === prev) return;
    prev = step;
    range.value = String(step);
    range.setAttribute("aria-valuetext", step === 0 ? "Assembled" : step === 16 ? "Exploded" : Math.round(step / 16 * 100) + "% open");
    const frame = 15 - step;
    ctx.clearRect(0, 0, 720, 600);
    if (step === 0) ctx.drawImage(closed, 0, 0, 720, 600);
    else if (frame >= 0) ctx.drawImage(sheet, frame % 3 * 720, Math.floor(frame / 3) * 600, 720, 600, 0, 0, 720, 600);
    canvas.hidden = step === 16;
    poster.hidden = !canvas.hidden;
  }
  function sync() {
    queued = false;
    if (manual) return;
    if (reduced.matches || navigator.connection?.saveData) {
      show(16);
      return;
    }
    const { top, height } = holder.getBoundingClientRect();
    const visible = (innerHeight - top) / Math.min(height * .92, innerHeight * .72);
    show(Math.min(16, Math.max(0, Math.round(16 * (visible - .12) / .81))));
  }
  function schedule() {
    if (!manual && !queued) {
      queued = true;
      requestAnimationFrame(sync);
    }
  }
  function start() {
    sheet.src = "assets/img/orbit-3.webp";
    closed.src = "assets/img/node-key.webp";
    Promise.all([sheet.decode(), closed.decode()]).then(() => {
      holder.querySelector(".cutaway-input").hidden = false;
      range.addEventListener("input", () => {
        manual = true;
        show(Number(range.value));
      });
      window.addEventListener("scroll", schedule, {passive:true});
      window.addEventListener("resize", schedule);
      reduced.addEventListener("change", schedule);
      sync();
    }).catch(() => { /* Still image and CAD drawings remain available. */ });
  }
  if (!("IntersectionObserver" in window)) start();
  else {
    const io = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) {
        io.disconnect();
        start();
      }
    }, {rootMargin:"700px"});
    io.observe(holder);
  }
})();
