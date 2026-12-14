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

  // Reveal on scroll: anything already inside the initial viewport shows immediately with zero delay.
  var items = d.querySelectorAll(".rv");
  if (!("IntersectionObserver" in window)) {
    Array.prototype.forEach.call(items, function (n) { n.classList.add("in", "done"); });
  } else {
    var vh = window.innerHeight || 800;
    var io = new IntersectionObserver(function (entries) {
      var batch = entries.filter(function (en) { return en.isIntersecting; }).sort(function (a, b) {
        var ra = a.boundingClientRect, rb = b.boundingClientRect;
        return (ra.top - rb.top) || (ra.left - rb.left);
      });
      batch.forEach(function (en, i) {
        var el = en.target, delay = Math.min(i, 5) * 55;
        el.style.setProperty("--d", delay + "ms");
        el.classList.add("in");
        io.unobserve(el);
        setTimeout(function () { el.classList.add("done"); }, 520 + delay);
      });
    }, { rootMargin: "0px 0px 15% 0px", threshold: 0 });
    Array.prototype.forEach.call(items, function (n) {
      if (n.getBoundingClientRect().top < vh * 0.96) {
        n.classList.add("in", "done");
      } else {
        io.observe(n);
      }
    });
    setTimeout(function () {
      Array.prototype.forEach.call(d.querySelectorAll(".rv:not(.in)"), function (el) {
        el.classList.add("in"); io.unobserve(el);
        setTimeout(function () { el.classList.add("done"); }, 520);
      });
    }, 2000);
  }

  // Visual & keyboard horizontal-scroll hint for wide mobile tables
  var wraps = d.querySelectorAll(".tbl-wrap");
  if (wraps.length) {
    var hints = [];
    Array.prototype.forEach.call(wraps, function (w, idx) {
      var hint = d.createElement("p");
      hint.className = "tbl-hint";
      hint.textContent = "Swipe or scroll sideways to see every column \u2192";
      hint.hidden = true;
      w.parentNode.insertBefore(hint, w);
      var dismissed = false;
      w.addEventListener("scroll", function () {
        if (w.scrollLeft > 8) { dismissed = true; hint.hidden = true; }
      }, { passive: true });
      hints.push({
        check: function () {
          var wide = w.scrollWidth > w.clientWidth + 2;
          if (wide) {
            w.setAttribute("tabindex", "0");
            w.setAttribute("role", "region");
            if (!w.getAttribute("aria-label")) w.setAttribute("aria-label", "Scrollable comparison table " + (idx + 1));
          } else {
            w.removeAttribute("tabindex");
          }
          hint.hidden = !wide || dismissed;
        }
      });
    });
    var syncHints = function () { hints.forEach(function (h) { h.check(); }); };
    window.addEventListener("resize", syncHints, { passive: true });
    syncHints();
  }

  // Accessible click-to-enlarge native <dialog> lightbox for exhibit charts & figures
  var zoomImgs = d.querySelectorAll(".exhibit-plot > img, .fig > img");
  if (zoomImgs.length && typeof HTMLDialogElement === "function") {
    var dlg = d.createElement("dialog");
    dlg.className = "lightbox";
    dlg.setAttribute("aria-label", "Enlarged figure");
    dlg.innerHTML = '<div class="lb-head"><b class="lb-title">Inspect figure</b><button type="button" class="lb-close">Close (Esc)</button></div><img alt=""><p class="lb-cap"></p>';
    d.body.appendChild(dlg);
    var lbImg = dlg.querySelector("img"), lbCap = dlg.querySelector(".lb-cap"), lbClose = dlg.querySelector(".lb-close");
    var lastTrigger = null;
    lbClose.addEventListener("click", function () { dlg.close(); });
    dlg.addEventListener("click", function (e) { if (e.target === dlg) dlg.close(); });
    dlg.addEventListener("close", function () { if (lastTrigger) { lastTrigger.focus(); lastTrigger = null; } });
    Array.prototype.forEach.call(zoomImgs, function (img) {
      var btnWrap = d.createElement("button");
      btnWrap.type = "button";
      btnWrap.className = "zoom-wrap";
      btnWrap.setAttribute("aria-label", "Enlarge image: " + (img.alt || "validation figure"));
      img.parentNode.insertBefore(btnWrap, img);
      btnWrap.appendChild(img);
      var badge = d.createElement("span");
      badge.className = "zoom-badge";
      badge.setAttribute("aria-hidden", "true");
      badge.textContent = "Zoom";
      btnWrap.appendChild(badge);
      btnWrap.addEventListener("click", function () {
        lastTrigger = btnWrap;
        lbImg.src = img.currentSrc || img.src;
        lbImg.alt = img.alt || "";
        var fig = btnWrap.closest("figure");
        var fc = fig && fig.querySelector("figcaption");
        lbCap.textContent = fc ? fc.textContent : (img.alt || "");
        dlg.showModal();
        lbClose.focus();
      });
    });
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

  // Cookieless first-party Vercel Web Analytics (active only on *.vercel.app hosts)
  if (/\.vercel\.app$/i.test(location.hostname || "")) {
    window.va = window.va || function () { (window.vaq = window.vaq || []).push(arguments); };
    var vaScript = d.createElement("script");
    vaScript.defer = true;
    vaScript.src = "/_vercel/insights/script.js";
    d.head.appendChild(vaScript);
  }
})();
