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
  const views = [
    ["node-key", "Witness Node", "V3 concept", photo.alt],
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
      const animate = ctx && !motion.matches && !navigator.connection?.saveData;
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

  // Share a single player between the hero and the inline film section.
  const film = $(".film-dialog");
  const trigger = $(".film-link");
  const video = $(".film-video");
  const inline = $(".film-shell");
  if (typeof film.showModal === "function") {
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
  let animation = 0;
  if (!D) {
    $(".scope-controls").hidden = true;
    return;
  }
  const scenario = D.SCENARIOS.frozen;
  let audioOn = false;
  let played = false;
  let start = 0;
  let audioRequest = 0;
  let progressAt = 0;
  let audioTime = 0;
  let last = -1;
  function draw() {
    const t = Number(time.value);
    if (last === t) return;
    last = t;
    const result = D.stateAt(scenario.id, t);
    const scope = $(".scope");
    $("#scope-time").textContent = "+" + t + " s";
    $("#scope-pump").textContent = result.pumpRunning ? "Running" : "Stopped";
    const points = [];
    for (let i = 0; i <= 120; i++) {
      const v = D.vibration(scenario, t - 60 + i / 2);
      points.push((i * 500 / 120).toFixed(1) + " " + (35 + 43 * v).toFixed(2));
    }
    $("#wave").setAttribute("d", "M" + points.join("L"));
    time.setAttribute("aria-valuetext", t + " seconds, " + result.trust);
    if (scope.dataset.state !== result.trust) {
      scope.dataset.state = result.trust;
      $(".scope-result strong").textContent = result.trust[0].toUpperCase() + result.trust.slice(1);
    }
    const message = $(".scope-result span");
    if (message.textContent !== result.headline) message.textContent = result.headline;
  }
  function stop() {
    cancelAnimationFrame(animation);
    animation = 0;
    audioRequest++;
    sound.pause();
    play.setAttribute("aria-label", "Play frozen screen drill at 10 times speed");
    play.querySelector("path").setAttribute("d", "M6 4v14l12-7Z");
  }
  function setAudio(on) {
    audioOn = on;
    listen.classList.toggle("on", on);
    listen.querySelector("span").textContent = on ? "Mute" : "Listen";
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
      // Keep the timeline usable even if the browser blocks sound or the file fails.
      if (request === audioRequest) noSound();
    });
  }
  sound.addEventListener("error", noSound);
  function run() {
    if (!played || time.value === time.max) time.value = "0";
    played = true;
    video.pause();
    draw();
    play.setAttribute("aria-label", "Pause drill");
    play.querySelector("path").setAttribute("d", "M5 4h4v14H5zM13 4h4v14h-4Z");
    start = performance.now() - Number(time.value) * 100;
    if (audioOn) playAudio();
    function tick(now) {
      if (audioOn) {
        if (sound.currentTime !== audioTime) {
          audioTime = sound.currentTime;
          progressAt = now;
        } else if (now - progressAt > 2500) noSound();
      }
      // Use the audio clock during playback so the chimes and warning agree after a seek.
      const t = audioOn ? (sound.ended ? Number(time.max) : sound.currentTime * 10) : (now - start) / 100;
      time.value = String(Math.floor(t));
      draw();
      if (time.value === time.max) stop();
      else animation = requestAnimationFrame(tick);
    }
    animation = requestAnimationFrame(tick);
  }
  play.addEventListener("click", () => animation ? stop() : run());
  listen.addEventListener("click", () => {
    $("#sound-note").textContent = "";
    setAudio(!audioOn);
    if (!audioOn) return;
    if (animation) playAudio();
    else run();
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
