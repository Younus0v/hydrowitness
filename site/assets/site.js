/* Shared page navigation, progressive disclosure and keyboard support. */
(function () {
  "use strict";
  var d = document;
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Inertial scrolling for mouse wheels and trackpads (Lenis, MIT licence, kept in assets/vendor/).
  // Touch screens keep their own native scrolling. If the library is missing or fails, the page scrolls natively.
  if (!reduce && typeof window.Lenis === "function") {
    try { new window.Lenis({
      autoRaf: true,
      lerp: 0.16,
      anchors: false,
      prevent: function (el) { return el.matches("dialog, [data-lenis-prevent], .tbl-wrap, .mode-bar"); }
    }); } catch (e) { /* native scrolling */ }
  }

  // Consume only horizontal drags on the product. Otherwise a quick swipe can
  // start a native fling that swallows the next tap. Keep vertical scroll and zoom.
  var product = d.querySelector(".turntable, .node3d-stage canvas");
  if (product) {
    var origin;
    product.addEventListener("touchstart", function (e) {
      origin = e.touches.length === 1 ? e.touches[0] : null;
    }, { passive: true });
    product.addEventListener("touchmove", function (e) {
      if (!origin || !e.cancelable || e.touches.length !== 1) return;
      var finger = e.touches[0];
      if (Math.abs(finger.clientX - origin.clientX) > Math.abs(finger.clientY - origin.clientY)) e.preventDefault();
    }, { passive: false });
  }

  // mobile menu
  var btn = d.querySelector(".menu-btn"), menu = d.getElementById("menu");
  if (btn && menu) {
    var setOpen = function (open) {
      menu.classList.toggle("open", open);
      btn.setAttribute("aria-expanded", String(open));
      btn.querySelector(".sr").textContent = open ? "Close menu" : "Menu";
    };
    var wide = window.matchMedia("(min-width:1001px)");
    wide.addEventListener("change", function () { setOpen(false); });
    btn.addEventListener("click", function () { setOpen(!menu.classList.contains("open")); });
    d.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && menu.classList.contains("open")) { setOpen(false); btn.focus(); }
    });
    d.addEventListener("click", function (e) { if (!menu.contains(e.target) && !btn.contains(e.target)) setOpen(false); });
    d.addEventListener("focusin", function (e) {
      if (!menu.contains(e.target) && !btn.contains(e.target)) setOpen(false);
    });
    window.addEventListener("pageshow", function () { setOpen(false); });
    menu.addEventListener("click", function (e) { if (e.target.closest("a")) setOpen(false); });
  }

  // Keep the section index within reach on the longer pages. It remains
  // a regular list of links when JavaScript is disabled.
  var index = d.querySelector(".subnav");
  if (index) {
    var toggle = index.querySelector("button");
    var sectionLinks = Array.from(index.querySelectorAll("a"));
    var sections = sectionLinks.map(function (link) { return d.getElementById(link.hash.slice(1)); });
    var selected = -2;
    var tick = 0;
    function closeIndex() {
      toggle.setAttribute("aria-expanded", "false");
    }
    function markSection() {
      tick = 0;
      var line = index.getBoundingClientRect().bottom + 40;
      var latest = -1;
      sections.forEach(function (section, i) {
        if (section && section.getBoundingClientRect().top <= line) latest = i;
      });
      if (selected === latest) return;
      if (selected >= 0) sectionLinks[selected].removeAttribute("aria-current");
      selected = latest;
      if (selected >= 0) sectionLinks[selected].setAttribute("aria-current", "location");
      toggle.querySelector("span").textContent = selected < 0 ? "On this page" : sectionLinks[latest].textContent;
    }
    function scheduleIndex() {
      if (!tick) tick = requestAnimationFrame(markSection);
    }
    toggle.addEventListener("click", function () {
      toggle.setAttribute("aria-expanded", String(toggle.getAttribute("aria-expanded") !== "true"));
    });
    index.addEventListener("click", function (e) {
      if (e.target.closest("a")) closeIndex();
    });
    index.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && toggle.getAttribute("aria-expanded") === "true") {
        closeIndex();
        toggle.focus();
      }
    });
    ["click", "focusin"].forEach(function (event) {
      d.addEventListener(event, function (e) { if (!index.contains(e.target)) closeIndex(); });
    });
    window.addEventListener("scroll", scheduleIndex, {passive:true});
    window.addEventListener("resize", scheduleIndex);
    window.addEventListener("pageshow", closeIndex);
    markSection();
  }

  // Give the transparent header a solid backdrop over content.
  var nav = d.querySelector(".nav");
  if (nav) {
    var onScroll = function () {
      nav.classList.toggle("scrolled", (window.scrollY || 0) > 8);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  // Only the selected scenario is visible, including to assistive technology.
  var modeTabs = d.querySelectorAll("[data-mode-btn]");
  var modePanels = d.querySelectorAll("[data-mode-panel]");
  if (modeTabs.length && modePanels.length) {
    Array.prototype.forEach.call(modeTabs, function (tab) {
      tab.addEventListener("click", function () {
        var id = tab.getAttribute("data-mode-btn");
        Array.prototype.forEach.call(modeTabs, function (t) {
          t.setAttribute("aria-pressed", String(t === tab));
        });
        Array.prototype.forEach.call(modePanels, function (p) {
          p.hidden = p.getAttribute("data-mode-panel") !== id;
        });
      });
    });
  }

  var copy = d.querySelector("[data-copy]");
  if (copy) {
    var origLabel = copy.textContent;
    var copyTimer = 0;
    copy.addEventListener("click", async function () {
      var status = d.querySelector(".copy-status");
      try {
        await navigator.clipboard.writeText(copy.dataset.copy);
        copy.textContent = "Copied \u2713";
        if (status) status.textContent = "Address copied to clipboard.";
        if (copyTimer) clearTimeout(copyTimer);
        copyTimer = setTimeout(function () { copy.textContent = origLabel; }, 3500);
      } catch (err) {
        var range = d.createRange();
        var mailEl = d.getElementById("mail");
        if (mailEl) {
          range.selectNodeContents(mailEl);
          var selection = window.getSelection();
          selection.removeAllRanges();
          selection.addRange(range);
        }
        if (status) status.textContent = "Address selected. Use your device\u2019s Copy command.";
      }
    });
  }

  // Prepare an email locally. No user input goes to the site server.
  var pilotForm = d.getElementById("pilot-form");
  if (pilotForm) {
    var pStatus = d.getElementById("pilot-status");
    var pCopyBtn = d.getElementById("pilot-copy");
    function buildInquiry() {
      var name = (d.getElementById("pf-name").value || "").trim();
      var org = (d.getElementById("pf-org").value || "").trim();
      var role = (d.getElementById("pf-role").value || "").trim();
      var pumps = (d.getElementById("pf-pumps").value || "").trim();
      var msg = (d.getElementById("pf-msg").value || "").trim();
      var subj = "HydroWitness Inquiry" + (role ? " (" + role + ")" : "") + (org ? " - " + org : "");
      var lines = [
        "Hello Static Head Labs Team,",
        "",
        "Name: " + (name || "Not provided"),
        "Organization / Utility: " + (org || "Not provided"),
        "Role: " + (role || "Not provided"),
        "Pump Stations / Scale: " + (pumps || "Not specified"),
        "",
        "Details:",
        msg || "Interested in a walkthrough or supervised, read-only trial."
      ];
      return { subj: subj, body: lines.join("\n") };
    }
    pilotForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var q = buildInquiry();
      var email = pilotForm.getAttribute("data-email") || "hydrowitness@gmail.com";
      window.location.href = "mailto:" + email + "?subject=" + encodeURIComponent(q.subj) + "&body=" + encodeURIComponent(q.body);
      if (pStatus) pStatus.textContent = "If your mail app opened, review the draft there. Otherwise use Copy Inquiry.";
    });
    if (pCopyBtn) {
      pCopyBtn.addEventListener("click", async function () {
        var q = buildInquiry();
        var orig = pCopyBtn.textContent;
        try {
          await navigator.clipboard.writeText("To: " + (pilotForm.getAttribute("data-email") || "hydrowitness@gmail.com") + "\nSubject: " + q.subj + "\n\n" + q.body);
          pCopyBtn.textContent = "Copied \u2713";
          if (pStatus) pStatus.textContent = "Full inquiry copied. Paste into any email client to send.";
          setTimeout(function () { pCopyBtn.textContent = orig; }, 2200);
        } catch (err) {
          if (pStatus) pStatus.textContent = "Could not copy automatically. Click Open Email Draft instead.";
        }
      });
    }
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

  }

  // Wide tables and code samples can be scrolled using the keyboard.
  var wraps = d.querySelectorAll(".tbl-wrap, pre.code");
  if (wraps.length) {
    var hints = [];
    Array.prototype.forEach.call(wraps, function (w, idx) {
      if (w.matches("pre")) {
        hints.push({
          check: function () {
            if (w.scrollWidth > w.clientWidth + 2) w.tabIndex = 0;
            else w.removeAttribute("tabindex");
          }
        });
        return;
      }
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
    if (d.fonts) d.fonts.ready.then(syncHints);
    d.addEventListener("toggle", syncHints, true);
  }

  // Accessible click-to-enlarge native <dialog> lightbox for exhibit charts & figures
  var zoomImgs = d.querySelectorAll(".exhibit-plot > img, .fig > img");
  if (zoomImgs.length && typeof HTMLDialogElement === "function") {
    var dlg = d.createElement("dialog");
    dlg.className = "lightbox";
    dlg.setAttribute("data-lenis-prevent", "");
    dlg.setAttribute("aria-label", "Enlarged figure");
    dlg.innerHTML = '<div class="lb-head"><b class="lb-title">Inspect figure</b><button type="button" class="lb-close">Close (Esc)</button></div><div class="lb-media"></div><p class="lb-cap"></p>';
    d.body.appendChild(dlg);
    var lbMedia = dlg.querySelector(".lb-media"), lbCap = dlg.querySelector(".lb-cap"), lbClose = dlg.querySelector(".lb-close");
    var lastTrigger = null;
    lbClose.addEventListener("click", function () { dlg.close(); });
    dlg.addEventListener("click", function (e) { if (e.target === dlg) dlg.close(); });
    dlg.addEventListener("close", function () {
      lbMedia.textContent = "";
      if (lastTrigger) { lastTrigger.focus(); lastTrigger = null; }
    });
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
        lbMedia.textContent = "";
        var fullImg = d.createElement("img");
        fullImg.src = img.currentSrc || img.src;
        fullImg.alt = img.alt || "";
        lbMedia.appendChild(fullImg);
        var fig = btnWrap.closest("figure");
        var fc = fig && fig.querySelector("figcaption");
        lbCap.textContent = fc ? fc.textContent : (img.alt || "");
        dlg.showModal();
        lbClose.focus();
      });
    });
  }

  // Fetch another page when a visitor shows interest in its link.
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
