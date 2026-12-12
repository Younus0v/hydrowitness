/* Shared behaviour: inertial scrolling, the mobile menu, the nav's border and reading progress on scroll,
 * staggered reveal, the facts strip, one-click email copy, and quiet prefetching of the other pages.
 * Everything here is decoration: with JavaScript off the pages read the same, minus the movement. */
(function () {
  "use strict";
  var d = document;
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Inertial scrolling for mouse wheels and trackpads (Lenis, MIT licence, kept in assets/vendor/).
  // Touch screens keep their own native scrolling. If the library is missing or fails, the page scrolls natively.
  if (!reduce && typeof window.Lenis === "function") {
    try { new window.Lenis({ autoRaf: true, lerp: 0.1, anchors: { offset: -84 } }); } catch (e) { /* native scrolling */ }
  }

  // mobile menu
  var btn = d.querySelector(".menu-btn"), menu = d.querySelector(".menu");
  if (btn && menu) {
    var setOpen = function (open) {
      menu.classList.toggle("open", open);
      btn.setAttribute("aria-expanded", String(open));
      btn.textContent = open ? "Close" : "Menu";
    };
    btn.addEventListener("click", function () { setOpen(!menu.classList.contains("open")); });
    d.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && menu.classList.contains("open")) { setOpen(false); btn.focus(); }
    });
    d.addEventListener("click", function (e) { if (!menu.contains(e.target) && e.target !== btn) setOpen(false); });
    menu.addEventListener("click", function (e) { if (e.target.closest("a")) setOpen(false); });
  }

  // nav scrolled elevation and thin reading-progress bar
  var nav = d.querySelector(".nav");
  if (nav) {
    var onScroll = function () {
      var y = window.scrollY || 0;
      nav.classList.toggle("scrolled", y > 8);
      var max = Math.max(1, d.documentElement.scrollHeight - window.innerHeight);
      nav.style.setProperty("--scroll", Math.min(1, Math.max(0, y / max)).toFixed(4));
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });
    onScroll();
  }

  // scientific validation chart switcher on homepage
  var chartDecks = d.querySelectorAll("[data-chart-deck]");
  Array.prototype.forEach.call(chartDecks, function (deck) {
    var tabs = deck.querySelectorAll("[data-chart-tab]");
    var panels = deck.querySelectorAll("[data-chart-panel]");
    Array.prototype.forEach.call(tabs, function (tab) {
      tab.addEventListener("click", function () {
        var id = tab.getAttribute("data-chart-tab");
        Array.prototype.forEach.call(tabs, function (t) {
          t.setAttribute("aria-selected", String(t === tab));
        });
        Array.prototype.forEach.call(panels, function (p) {
          p.hidden = p.getAttribute("data-chart-panel") !== id;
        });
      });
    });
  });

  // one-click copy button on contact page
  var copyBtn = d.querySelector("[data-copy]");
  if (copyBtn) {
    var orig = copyBtn.textContent;
    copyBtn.addEventListener("click", function () {
      var val = copyBtn.getAttribute("data-copy") || "";
      if (!val || !navigator.clipboard || !navigator.clipboard.writeText) return;
      navigator.clipboard.writeText(val).then(function () {
        copyBtn.textContent = "Copied address";
        setTimeout(function () { copyBtn.textContent = orig; }, 2200);
      }).catch(function () { /* clipboard blocked */ });
    });
  }

  // the facts strip: a second copy lets the loop run without a seam; screen readers skip it
  var track = d.querySelector(".track");
  if (track && !reduce) {
    Array.prototype.slice.call(track.children).forEach(function (n) {
      var c = n.cloneNode(true);
      c.setAttribute("aria-hidden", "true");
      track.appendChild(c);
    });
  }

  // Reveal on scroll. Blocks that arrive in the same moment (a row of cards, a set of steps) appear one after another:
  // rising and fading normally, fading only (site.css) for anyone whose system asks for reduced motion.
  var items = d.querySelectorAll(".rv");
  if (!("IntersectionObserver" in window)) {
    Array.prototype.forEach.call(items, function (n) { n.classList.add("in"); });
  } else {
    var io = new IntersectionObserver(function (entries) {
      var batch = entries.filter(function (en) { return en.isIntersecting; }).sort(function (a, b) {
        var ra = a.boundingClientRect, rb = b.boundingClientRect;
        return (ra.top - rb.top) || (ra.left - rb.left);
      });
      batch.forEach(function (en, i) {
        var el = en.target, delay = Math.min(i, 5) * 85;
        el.style.setProperty("--d", delay + "ms");
        el.classList.add("in");
        io.unobserve(el);
        // once it has arrived, drop the delay so hover effects answer at once
        setTimeout(function () { el.classList.add("done"); }, 880 + delay + 60);
      });
    }, { rootMargin: "0px 0px 15% 0px", threshold: 0 });
    Array.prototype.forEach.call(items, function (n) { io.observe(n); });
    // Safety net: nothing stays hidden waiting for a scroll. Whatever has not appeared after 2.5 s appears now.
    setTimeout(function () {
      Array.prototype.forEach.call(d.querySelectorAll(".rv:not(.in)"), function (el) {
        el.classList.add("in"); io.unobserve(el);
        setTimeout(function () { el.classList.add("done"); }, 900);
      });
    }, 2500);
  }

  // Prefetch the other pages once the browser is idle, and again when a link is pointed at, so a click opens at once.
  var conn = navigator.connection || {};
  if (!conn.saveData && !/(^|-)2g$/.test(conn.effectiveType || "")) {
    var seen = {};
    var prefetch = function (href) {
      if (!href || seen[href]) return;
      seen[href] = true;
      var l = d.createElement("link");
      l.rel = "prefetch"; l.href = href; l.as = "document";
      d.head.appendChild(l);
    };
    var local = function (a) {                         // a same-folder page link such as "team.html"
      var h = a.getAttribute("href") || "";
      return /^[a-z-]+\.html$/.test(h) && a.pathname.split("/").pop() !== location.pathname.split("/").pop() ? h : "";
    };
    var links = Array.prototype.slice.call(d.querySelectorAll("a[href$='.html']"));
    var warm = function () { links.forEach(function (a) { prefetch(local(a)); }); };
    if ("requestIdleCallback" in window) window.requestIdleCallback(warm, { timeout: 2500 }); else setTimeout(warm, 1500);
    links.forEach(function (a) {
      ["pointerenter", "focus", "touchstart"].forEach(function (ev) {
        a.addEventListener(ev, function () { prefetch(local(a)); }, { passive: true, once: true });
      });
    });
  }
})();
