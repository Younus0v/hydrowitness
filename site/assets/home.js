/* The gallery uses ray-traced frames. Keep stills available on narrow connections
   and whenever a transition asset fails. No animation clock runs at rest. */
(function () {
  "use strict";
  const $ = selector => document.querySelector(selector);
  const stage = $(".turntable");
  const photo = stage.querySelector("img");
  const canvas = stage.querySelector("canvas");
  const ctx = canvas.getContext("2d");
  const controls = $(".orbit-nav");
  const caption = $(".gallery-caption");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const motionBtn = $(".motion");
  const views = [
    ["node-key", "Witness Node", "IP65 target · EVT-01 verified", photo.alt],
    ["node-port", "Clamp channel", "Side view", "Side view of the Witness Node showing its central strap channel and grip."],
    ["node-parts", "Inside the node", "Exploded", "Exploded view of the top controls, lid, circuit board and lower housing."]
  ];
  const images = new Map();
  const index = i => (i + views.length) % views.length;
  let current = 0;
  let requested = 0;
  let busy = false;

  function load(name) {
    if (!images.has(name)) {
      const image = new Image();
      image.src = "assets/img/" + name + ".webp";
      images.set(name, image.decode().then(() => image).catch(() => {
        images.delete(name);
        return null;
      }));
    }
    return images.get(name);
  }

  function playSheet(sheet, forward) {
    return new Promise(resolve => {
      let start;
      let drawn;
      const tick = now => {
        if (start === undefined) start = now;
        const t = Math.min(1, (now - start) / 610);
        if (t === 1 || motion.matches || document.hidden) {
          resolve();
          return;
        }
        const step = Math.min(14, Math.floor(15 * (t - Math.sin(2 * Math.PI * t) * .52 / (2 * Math.PI))));
        const frame = forward ? step : 14 - step;
        if (frame !== drawn) {
          ctx.clearRect(0, 0, 720, 600);
          ctx.drawImage(sheet, frame % 3 * 720, Math.floor(frame / 3) * 600, 720, 600, 0, 0, 720, 600);
          drawn = frame;
          canvas.hidden = false;
          stage.classList.add("show-frames");
        }
        requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
  }

  async function change(direction) {
    requested = index(requested + direction);
    if (busy) return;
    busy = true;
    stage.setAttribute("aria-busy", "true");
    while (requested !== current) {
      const next = requested;
      const forward = index(current + 1) === next;
      const [name, title, description, alt] = views[next];
      const still = load(name);
      const motionPaused = motionBtn && motionBtn.classList.contains("paused");
      const animate = ctx && !motionPaused && !motion.matches && !navigator.connection?.saveData;
      const sheet = animate && load("orbit-" + (1 + (forward ? current : next)));
      const image = await still;
      if (!image) {
        caption.querySelector("span").textContent = "View unavailable";
        requested = current;
        break;
      }
      const frames = sheet && await Promise.race([sheet, new Promise(done => setTimeout(done, 350))]);
      if (frames) await playSheet(frames, forward);
      photo.src = image.src;
      photo.alt = alt;
      canvas.hidden = true;
      stage.classList.remove("show-frames");
      current = next;
      stage.dataset.view = String(next);
      caption.querySelector("b").textContent = title;
      caption.querySelector("span").textContent = description;
      $("#slide").textContent = "0" + (next + 1);
      $(".counter").style.setProperty("--progress", next * 100 + "%");
    }
    stage.setAttribute("aria-busy", "false");
    busy = false;
  }

  controls.firstElementChild.onclick = () => change(-1);
  controls.lastElementChild.onclick = () => change(1);
  controls.addEventListener("keydown", event => {
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      change(event.key === "ArrowRight" ? 1 : -1);
    }
  });
  let startX;
  stage.addEventListener("pointerdown", e => {
    if (e.button !== 0 || !e.isPrimary) return;
    startX = e.clientX;
    stage.setPointerCapture(e.pointerId);
  });
  stage.addEventListener("pointerup", e => {
    if (startX === undefined || !e.isPrimary) return;
    const dx = e.clientX - startX;
    startX = undefined;
    if (Math.abs(dx) > 30) change(dx < 0 ? 1 : -1);
  });
  stage.addEventListener("pointercancel", () => { startX = undefined; });

  // Interactive pump anatomy hotspots synced with accordion topics.
  const anatomy = $(".pump-layout");
  if (anatomy) {
    const pins = Array.from(anatomy.querySelectorAll("[data-spot]"));
    const topics = Array.from(anatomy.querySelectorAll("[data-topic]"));
    function inspect(idx) {
      anatomy.dataset.focus = String(idx);
      topics.forEach((button, i) => {
        const selected = idx === i;
        button.setAttribute("aria-expanded", String(selected));
        button.setAttribute("aria-disabled", String(selected));
        const panel = document.getElementById(button.getAttribute("aria-controls"));
        if (panel) panel.hidden = !selected;
        if (pins[i]) pins[i].setAttribute("aria-pressed", String(selected));
      });
    }
    topics.forEach((button, i) => {
      button.addEventListener("click", () => inspect(i));
      if (pins[i]) pins[i].addEventListener("click", () => inspect(i));
    });
    inspect(0);
  }

  // Share a single player between the hero and the inline film section.
  const film = $(".film-dialog");
  const trigger = $(".film-link");
  const video = $(".film-video");
  const inline = $(".film-shell");
  if (film && typeof film.showModal === "function") {
    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.addEventListener("click", event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      event.stopPropagation();
      stop();
      inline.classList.add("away");
      $(".film-screen").append(video);
      film.showModal();
      video.play().catch(() => { /* Native controls remain available. */ });
    });
    film.querySelector("button").addEventListener("click", () => film.close());
    film.addEventListener("click", e => { if (e.target === film) film.close(); });
    film.addEventListener("close", () => {
      video.pause();
      inline.append(video);
      inline.classList.remove("away");
      if (film.returnValue === "transcript") {
        film.returnValue = "";
        const notes = $(".film-notes");
        notes.open = true;
        notes.querySelector("summary").focus({preventScroll: true});
        notes.scrollIntoView({block:"start"});
      } else trigger.focus({preventScroll:true});
    });
    $(".film-read").addEventListener("click", e => {
      e.preventDefault();
      e.stopPropagation();
      film.close("transcript");
    });
  }

  const D = window.HWDemo;
  const time = $("#signal-time");
  const play = $("#run-signal");
  const listen = $("#listen");
  const sound = $("#pump-sound");
  const heroWatch = $("#hero-watch-attack");
  const scopeTabs = Array.from(document.querySelectorAll("[data-scope-scen]"));
  const events = Array.from(document.querySelectorAll("[data-time]"));
  const moments = [
    "SCADA and the physical Witness Node still agree. Zero warning raised.",
    "Pump 2 physically stopped while the control screen stayed frozen on Running.",
    "The Witness Node and control screen disagree. Verify Pump 2 before trusting SCADA.",
    "Disagreement persisted and SCADA values froze. Screen untrusted; Lockout Playbook active."
  ];
  let animation = 0;
  if (!D) {
    $(".scope-controls").hidden = true;
    const fork = $(".fork");
    if (fork) fork.hidden = true;
    return;
  }
  let scenario = D.SCENARIOS.frozen;
  let audioOn = false;
  let played = false;
  let start = 0;
  let audioRequest = 0;
  let progressAt = 0;
  let audioTime = 0;
  let currentEvent = -1;
  let lastKey = "";
  function fmtClock(minutesLeft) {
    const mins = Math.max(0, Math.round(minutesLeft));
    const h = Math.floor(mins / 60);
    const m = mins % 60;
    return h + " h " + (m < 10 ? "0" : "") + m + " m";
  }
  function draw() {
    const t = Number(time.value);
    const key = scenario.id + ":" + t;
    if (lastKey === key) return;
    lastKey = key;
    const result = D.stateAt(scenario.id, t);
    const scope = $(".scope");

    if (events.length) {
      const nextEvent = scenario.id === "frozen"
        ? events.reduce((reached, button, i) => t >= Number(button.dataset.time) ? i : reached, 0)
        : (result.trust === "red" ? 3 : result.trust === "amber" ? 2 : result.pumpRunning ? 0 : 1);
      if (nextEvent !== currentEvent) {
        currentEvent = nextEvent;
        events.forEach((button, i) => button.setAttribute("aria-pressed", String(scenario.id === "frozen" && i === nextEvent)));
        const ctxEl = $(".scope-context");
        if (ctxEl) ctxEl.textContent = moments[nextEvent];
      }
    }

    $("#scope-time").textContent = "+" + t + " s";
    const lvl = D.level(scenario, t).toFixed(2);
    const flw = D.flow(scenario, t);
    const scadaTag = scenario.id === "frozen" ? "Frozen values" : scenario.id === "replay" ? "Looped 30 min old" : "Forged normal";
    const scadaEl = $("#scope-scada");
    if (scadaEl) scadaEl.textContent = "Running · " + flw + " gpm · " + lvl + " ft (" + scadaTag + ")";
    $("#scope-pump").textContent = result.pumpRunning ? "Running · 0.64 g" : "Stopped · 0.02 g";
    const soundEl = $("#scope-sound");
    if (soundEl) soundEl.textContent = D.pumpRunning(scenario, t - 1) ? "Active hum" : "Quiet";

    const scadaPts = [];
    for (let i = 0; i <= 60; i++) {
      const u = t - 60 + i;
      const y = 27 - (D.level(scenario, u) - 14.2) * 34;
      scadaPts.push((i * 500 / 60).toFixed(1) + " " + Math.max(6, Math.min(48, y)).toFixed(1));
    }
    const scadaWave = $("#scada-wave");
    if (scadaWave) scadaWave.setAttribute("d", "M" + scadaPts.join("L"));

    const points = [];
    const soundPts = [];
    for (let i = 0; i <= 120; i++) {
      const u = t - 60 + i / 2;
      const v = D.vibration(scenario, u);
      const s = D.sound(scenario, u);
      points.push((i * 500 / 120).toFixed(1) + " " + (31 + 26 * v).toFixed(2));
      soundPts.push((i * 500 / 120).toFixed(1) + " " + (27 + 22 * s).toFixed(2));
    }
    $("#wave").setAttribute("d", "M" + points.join("L"));
    const waveSound = $("#wave-sound");
    if (waveSound) waveSound.setAttribute("d", "M" + soundPts.join("L"));

    time.setAttribute("aria-valuetext", scenario.label + ", " + t + " seconds, " + result.trust);
    if (scope.dataset.state !== result.trust) {
      scope.dataset.state = result.trust;
      $(".scope-result strong").textContent = result.trust[0].toUpperCase() + result.trust.slice(1);
    }
    const message = $(".scope-result span");
    if (message.textContent !== result.headline) message.textContent = result.headline;

    const clockVal = $("#scope-clock-val");
    const clockSub = $("#scope-clock-sub");
    const alertBox = $("#scope-alert");
    const alertBody = $("#scope-alert-body");
    const alertTag = $("#scope-alert-tag");
    const elapsedSinceStop = Math.max(0, t - scenario.pumpStopsAt);
    const marginMin = 852 - Math.floor(elapsedSinceStop / 20);
    if (clockVal && clockSub) {
      if (result.trust === "green") {
        clockVal.textContent = result.pumpRunning ? "Standby · SCADA & pump agree" : "Motor quiet · verifying threshold";
        clockSub.textContent = result.pumpRunning
          ? "Zero false alarms while physical vibration and acoustics match SCADA."
          : "Witness Node sees Pump 2 silent while SCADA still reports " + flw + " gpm.";
      } else if (result.trust === "amber") {
        clockVal.textContent = fmtClock(marginMin) + " conservative margin";
        clockSub.textContent = "Disagreement flagged. Inspect Pump 2 before trusting SCADA inflow.";
      } else {
        clockVal.textContent = fmtClock(marginMin) + " to 20 psi (0 gpm credited)";
        clockSub.textContent = "Screen untrusted. Unverified SCADA inflow dropped; Lockout Playbook open.";
      }
    }
    if (alertBox && alertBody && alertTag) {
      alertBox.hidden = result.trust === "green";
      if (result.trust === "amber") {
        alertTag.textContent = "AMBER · +" + t + " s";
        alertBody.textContent = "Witness Node reports Pump 2 stopped while SCADA claims " + flw + " gpm. Operator check requested before trusting screen.";
      } else if (result.trust === "red") {
        alertTag.textContent = "RED LATCHED · +" + t + " s";
        alertBody.textContent = "Do not trust SCADA screen. Pump 2 physically stopped. Conservative margin: " + fmtClock(marginMin) + " to 20 psi. Signed HMAC-SHA256 webhook dispatched.";
      }
    }
  }
  function stop() {
    cancelAnimationFrame(animation);
    animation = 0;
    audioRequest++;
    sound.pause();
    play.setAttribute("aria-label", "Play " + scenario.label.toLowerCase() + " drill at 10 times speed");
    play.querySelector("path").setAttribute("d", "M6 4v14l12-7Z");
  }
  function setAudio(on) {
    audioOn = on;
    listen.classList.toggle("on", on);
    listen.setAttribute("aria-pressed", String(on));
    listen.querySelector("span").textContent = on ? "Mute" : "Audio";
    listen.setAttribute("aria-label", on ? "Mute drill" : "Listen to simulated pump and alerts");
    if (!on) {
      audioRequest++;
      sound.pause();
      start = performance.now() - Number(time.value) * 100;
    }
  }
  function noSound() {
    if (!audioOn) return;
    setAudio(false);
    $("#sound-note").textContent = "Sound unavailable. The drill will continue silently.";
  }
  function playAudio() {
    const request = ++audioRequest;
    progressAt = performance.now();
    sound.currentTime = Number(time.value) / 10;
    sound.play().catch(() => {
      if (request === audioRequest) noSound();
    });
  }
  sound.addEventListener("error", noSound);
  function run(forceStart) {
    if (forceStart || !played || time.value === time.max) time.value = "0";
    played = true;
    video.pause();
    draw();
    play.setAttribute("aria-label", "Pause drill");
    play.querySelector("path").setAttribute("d", "M5 4h4v14H5zM13 4h4v14h-4Z");
    start = performance.now() - Number(time.value) * 100;
    if (audioOn && scenario.id === "frozen") playAudio();
    function tick(now) {
      const useAudio = audioOn && scenario.id === "frozen";
      if (useAudio) {
        if (sound.currentTime !== audioTime) {
          audioTime = sound.currentTime;
          progressAt = now;
        } else if (now - progressAt > 2500) noSound();
      }
      const t = useAudio ? (sound.ended ? Number(time.max) : sound.currentTime * 10) : (now - start) / 100;
      time.value = String(Math.min(Number(time.max), Math.floor(t)));
      draw();
      if (Number(time.value) >= Number(time.max)) stop();
      else animation = requestAnimationFrame(tick);
    }
    animation = requestAnimationFrame(tick);
  }
  function selectScenario(id, autoplay) {
    if (!D.SCENARIOS[id]) return;
    stop();
    scenario = D.SCENARIOS[id];
    currentEvent = -1;
    scopeTabs.forEach(btn => btn.setAttribute("aria-pressed", String(btn.dataset.scopeScen === id)));
    time.max = id === "forged" ? "130" : "110";
    if (id !== "frozen" && audioOn) {
      setAudio(false);
      $("#sound-note").textContent = "Audio track is synced to the Frozen screen drill; switched to silent visual replay.";
    } else {
      $("#sound-note").textContent = "";
    }
    if (motion.matches) {
      time.value = String(scenario.redAt || 95);
      draw();
      return;
    }
    if (autoplay) run(true);
    else {
      time.value = "0";
      draw();
    }
  }
  scopeTabs.forEach(btn => {
    btn.addEventListener("click", () => selectScenario(btn.dataset.scopeScen, true));
  });
  events.forEach(button => button.addEventListener("click", () => {
    played = true;
    if (scenario.id !== "frozen") selectScenario("frozen", false);
    stop();
    time.value = button.dataset.time;
    draw();
  }));
  if (heroWatch) {
    heroWatch.addEventListener("click", event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const target = $("#signal");
      if (target) target.scrollIntoView({ behavior: motion.matches ? "auto" : "smooth", block: "start" });
      selectScenario("frozen", true);
    });
  }
  play.addEventListener("click", () => animation ? stop() : run(false));
  listen.addEventListener("click", () => {
    $("#sound-note").textContent = "";
    if (scenario.id !== "frozen") selectScenario("frozen", false);
    setAudio(!audioOn);
    if (!audioOn) return;
    if (animation) playAudio();
    else run(false);
  });
  time.addEventListener("input", () => { played = true; stop(); draw(); });
  video.addEventListener("play", stop);
  document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(entries => {
      if (!entries[0].isIntersecting) stop();
    }).observe($(".scope"));
  }
  draw();
})();
