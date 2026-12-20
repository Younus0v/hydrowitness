/* Web demo backend + in-browser interactive sandbox.
 *
 * The page next to this file is the real HydroWitness dashboard. It normally talks to a Python server through /api/...
 * Here those calls are answered from recordings of the real engines running each drill on the simulated plant
 * (see hydrowitness/sim/web_recordings.py), layered with an in-memory browser sandbox for operator readings,
 * Lockout Playbook steps, acknowledgements, and live SHA-256 hash-chain verification.
 * No server, no network except the static files in this folder. Nothing leaves the browser.
 *
 * Address options:  app.html?scenario=forced_off_spoofed&op=1     (op=1 plays the scripted operator)
 *                   app.html?scenario=none                        (start from the empty screen and pick a drill)
 */
(function () {
  "use strict";
  var real = window.fetch.bind(window);
  var BASE = new URL(".", document.currentScript.src).href;
  var memo = {};
  var run = null;                                   // { rec, elapsed, speed, running, wall }
  var q = new URLSearchParams(location.search);

  var NOT_HERE = "Breaking things yourself (injecting custom faults into the simulated plant) needs the downloadable version. " +
                 "Here you can pick any drill, enter operator readings, check off Playbook steps, verify the SHA-256 log, pause, skip and change the speed.";

  /* Compact pure-JS SHA-256 so hash-chain verification works synchronously on any origin (no external code). */
  var K = [
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
  ];
  function sha256(str) {
    var bytes = new TextEncoder().encode(str);
    var bitLen = bytes.length * 8;
    var padLen = ((bytes.length + 9 + 63) & ~63);
    var buf = new Uint8Array(padLen);
    buf.set(bytes);
    buf[bytes.length] = 0x80;
    var dv = new DataView(buf.buffer);
    dv.setUint32(padLen - 8, Math.floor(bitLen / 4294967296), false);
    dv.setUint32(padLen - 4, bitLen >>> 0, false);
    var h0 = 0x6a09e667, h1 = 0xbb67ae85, h2 = 0x3c6ef372, h3 = 0xa54ff53a;
    var h4 = 0x510e527f, h5 = 0x9b05688c, h6 = 0x1f83d9ab, h7 = 0x5be0cd19;
    var w = new Uint32Array(64);
    for (var o = 0; o < padLen; o += 64) {
      for (var i = 0; i < 16; i++) w[i] = dv.getUint32(o + i * 4, false);
      for (var j = 16; j < 64; j++) {
        var s0 = ((w[j - 15] >>> 7) | (w[j - 15] << 25)) ^ ((w[j - 15] >>> 18) | (w[j - 15] << 14)) ^ (w[j - 15] >>> 3);
        var s1 = ((w[j - 2] >>> 17) | (w[j - 2] << 15)) ^ ((w[j - 2] >>> 19) | (w[j - 2] << 13)) ^ (w[j - 2] >>> 10);
        w[j] = (w[j - 16] + s0 + w[j - 7] + s1) >>> 0;
      }
      var a = h0, b = h1, c = h2, d = h3, e = h4, f = h5, g = h6, h = h7;
      for (var k = 0; k < 64; k++) {
        var S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
        var ch = (e & f) ^ ((~e) & g);
        var t1 = (h + S1 + ch + K[k] + w[k]) >>> 0;
        var S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
        var maj = (a & b) ^ (a & c) ^ (b & c);
        var t2 = (S0 + maj) >>> 0;
        h = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = b; b = a; a = (t1 + t2) >>> 0;
      }
      h0 = (h0 + a) >>> 0; h1 = (h1 + b) >>> 0; h2 = (h2 + c) >>> 0; h3 = (h3 + d) >>> 0;
      h4 = (h4 + e) >>> 0; h5 = (h5 + f) >>> 0; h6 = (h6 + g) >>> 0; h7 = (h7 + h) >>> 0;
    }
    return [h0, h1, h2, h3, h4, h5, h6, h7].map(function (x) { return x.toString(16).padStart(8, "0"); }).join("");
  }

  var PB_DISCLAIMER = "Template only. Follow your utility's own emergency response plan and your state's rules. This checklist gives no regulatory advice.";
  var PB_TEMPLATE = [
    { name: "Confirm", steps: [
      { id: "c1", text: "Read the physical pressure gauge and the tank sight glass at the site and enter both readings.", owner: "Operator", target: "within 5 min", status: "due" },
      { id: "c2", text: "Check the Witness Node lights at the pump and compare them with what the screen says.", owner: "Operator", target: "within 5 min", status: "due" },
      { id: "c3", text: "Call a second person and tell them what you see.", owner: "Operator", target: "within 5 min", status: "due" }
    ]},
    { name: "Contain", steps: [
      { id: "k1", text: "Take internet-exposed controllers and remote access off the network, following the utility's own plan.", owner: "Manager", target: "within 10% of clock", status: "due" },
      { id: "k2", text: "Switch to manual operation where it is safe to do so.", owner: "Operator", target: "within 10% of clock", status: "due" }
    ]},
    { name: "Prepare", steps: [
      { id: "p1", text: "Send a crew to the pump station and alert the manager.", owner: "Manager", target: "when 50% of the clock is left", status: "upcoming" },
      { id: "p2", text: "Contact the state drinking-water program, as your plan requires.", owner: "Manager", target: "when 50% of the clock is left", status: "upcoming" },
      { id: "p3", text: "Prepare the precautionary notice, as your plan requires.", owner: "Manager", target: "when 25% of the clock is left", status: "upcoming" }
    ]},
    { name: "Recover", steps: [
      { id: "r1", text: "Verify equipment state physically before restoring remote control.", owner: "Operator", target: "", status: "upcoming" },
      { id: "r2", text: "Record the sequence: export the evidence log and verify its chain.", owner: "Manager", target: "", status: "upcoming" }
    ]}
  ];

  function freshSandbox() {
    return { manual: [], pbStarted: null, pbDone: {}, acked: null, records: [], redAtS: null, lastChanges: [] };
  }
  var sandbox = freshSandbox();

  function load(rel) {
    if (!memo[rel]) memo[rel] = (async function () {
      var res = await real(BASE + rel);
      if (!res.ok) throw new Error("Could not load " + rel);
      if (rel.slice(-3) !== ".gz") return res.json();
      if (typeof DecompressionStream === "undefined") throw new Error("This browser is too old to open the recordings.");
      return JSON.parse(await new Response(res.body.pipeThrough(new DecompressionStream("gzip"))).text());
    })();
    return memo[rel];
  }

  function reply(obj, status) {
    return new Response(JSON.stringify(obj), { status: status || 200, headers: { "Content-Type": "application/json" } });
  }
  function fail(detail, status) { return reply({ detail: detail }, status || 400); }

  async function startRun(scenario, operator, speed) {
    var rec = await load("rec/" + scenario + "-" + (operator ? "op" : "noop") + ".json.gz");
    run = { rec: rec, elapsed: 0, speed: speed || 5, running: true, wall: performance.now() };
    sandbox = freshSandbox();
  }

  function tick() {
    var now = performance.now();
    if (run.running) run.elapsed += (now - run.wall) / 1000 * run.speed;
    run.wall = now;
  }

  function rawCurrent() {
    tick();
    var n = run.rec.frames.length, i = Math.min(Math.floor(run.elapsed / run.rec.dt), n - 1);
    var f = JSON.parse(JSON.stringify(run.rec.frames[i]));
    f.drill.speed = run.speed;
    f.drill.running = run.running && i < n - 1;     // the recording ends after 12 simulated minutes
    return f;
  }

  function computeChain(baseVerify) {
    var prev = (baseVerify && baseVerify.head_hash) || "0".repeat(64);
    var count = (baseVerify && baseVerify.records) || 0;
    var ok = !baseVerify || !!baseVerify.ok;
    for (var i = 0; i < sandbox.records.length; i++) {
      var r = sandbox.records[i];
      var payload = JSON.stringify({ type: r.type, source: r.source, ts: r.ts, content: r.content });
      var h = sha256(prev + "|" + payload);
      r._prev = prev;
      r._hash = h;
      prev = h;
      count++;
    }
    // Verify every chained sandbox link from the base head hash
    var cur = (baseVerify && baseVerify.head_hash) || "0".repeat(64);
    for (var j = 0; j < sandbox.records.length; j++) {
      var rec = sandbox.records[j];
      var expected = sha256(cur + "|" + JSON.stringify({ type: rec.type, source: rec.source, ts: rec.ts, content: rec.content }));
      if (rec._prev !== cur || rec._hash !== expected) {
        return { ok: false, bad_at: ((baseVerify && baseVerify.records) || 0) + j, message: "sandbox chain mismatch", records: count, head_hash: prev };
      }
      cur = expected;
    }
    return {
      ok: ok, bad_at: ok ? null : (baseVerify && baseVerify.bad_at),
      message: ok ? "chain intact" : (baseVerify && baseVerify.message) || "chain error",
      records: count, head_hash: prev
    };
  }

  function findStepText(stepId, pb) {
    var phases = (pb && pb.phases && pb.phases.length) ? pb.phases : PB_TEMPLATE;
    for (var i = 0; i < phases.length; i++) {
      for (var j = 0; j < phases[i].steps.length; j++) {
        if (phases[i].steps[j].id === stepId) return phases[i].steps[j].text;
      }
    }
    return stepId;
  }

  function applySandbox(f) {
    if (!sandbox.manual.length && !sandbox.pbStarted && !Object.keys(sandbox.pbDone).length && !sandbox.acked && !sandbox.records.length) {
      return f;
    }
    var sc = f.scada || null;
    var now = f.now || 0;
    // 1. Layer manual readings
    if (sandbox.manual.length) {
      var recent = sandbox.manual.slice().reverse();
      f.manual_recent = recent.concat(f.manual_recent || []);
      var existingIds = {};
      (f.trust.cards || []).forEach(function (c) { existingIds[c.id] = true; });
      var addedOpContradiction = false;
      var addedScore = 0;
      var custAddrs = {};
      (f.manual_recent || []).forEach(function (r) {
        if (r.kind === "customer_call") custAddrs[r.address || ("anon" + Math.round(r.t || 0))] = true;
      });
      sandbox.manual.forEach(function (m) {
        var age = Math.max(0, now - (m.t || now));
        if (m.kind === "pump_running" && m.pump_id) {
          var claim = sc && sc.pump_status ? sc.pump_status[m.pump_id] : null;
          var clash = claim != null && Boolean(m.value) !== Boolean(claim);
          if (f.quantities && Array.isArray(f.quantities.pumps)) {
            f.quantities.pumps.forEach(function (it) {
              if (it.pump_id === m.pump_id) {
                it.operator = { value: m.value ? "RUNNING" : "STOPPED", who: m.operator, age_s: age, note: "entered in browser sandbox" };
                if (clash) { it.status = "conflict"; it.status_text = "Operator reading contradicts what the screen claims."; }
                else { it.status = "independent"; it.status_text = "Operator confirmed the pump state directly."; }
              }
            });
          }
          var cid = "op:pump:" + m.pump_id;
          if (clash && !existingIds[cid]) {
            existingIds[cid] = true;
            addedOpContradiction = true;
            addedScore += 3.0;
            f.trust.cards.unshift({
              id: cid, kind: "operator", weight: 3.0, freshness: 1.0, confidence: 1.0, contribution: 3.0,
              title: m.pump_id + ": the operator sees something different from the screen",
              text: m.operator + " saw " + m.pump_id + " " + (m.value ? "RUNNING" : "STOPPED") + "; SCADA says " +
                    (claim ? "RUNNING" : "STOPPED") + ". Disagreement weight 3.0 (in-browser sandbox).",
              t: m.t
            });
          }
        } else if (m.kind === "tank_level_ft" && isFinite(Number(m.value))) {
          var lv = Number(m.value);
          if (f.clock) {
            f.clock.level_ft = lv;
            f.clock.needs_operator_reading = false;
            f.clock.quality = "fresh";
            f.clock.basis = "operator tank reading (" + lv.toFixed(2) + " ft, in-browser sandbox)";
          }
          if (f.quantities && f.quantities.tank) {
            f.quantities.tank.value_ft = lv;
            f.quantities.tank.status = (sc && sc.tank_level_ft != null && Math.abs(lv - sc.tank_level_ft) > 1.0) ? "conflict" : "independent";
            f.quantities.tank.rows = [{ source: "Operator (" + m.operator + ")", value: lv, age_s: age, kind: "operator", note: "in-browser sandbox" }]
              .concat(f.quantities.tank.rows || []);
          }
          if (sc && sc.tank_level_ft != null && Math.abs(lv - sc.tank_level_ft) > 1.0 && !existingIds["op:level"]) {
            existingIds["op:level"] = true;
            addedOpContradiction = true;
            addedScore += 3.0;
            f.trust.cards.unshift({
              id: "op:level", kind: "operator", weight: 3.0, freshness: 1.0, confidence: 1.0, contribution: 3.0,
              title: "Tank level: the operator's reading disagrees with the screen",
              text: m.operator + " read the tank at " + lv.toFixed(2) + " ft; SCADA shows " + sc.tank_level_ft.toFixed(2) + " ft. Disagreement weight 3.0 (in-browser sandbox).",
              t: m.t
            });
          }
        } else if (m.kind === "gauge_psi" && isFinite(Number(m.value))) {
          var psi = Number(m.value);
          var tol = Math.max(3.0, 0.2 * psi);
          var gclash = sc && sc.pressure_psi != null && Math.abs(psi - sc.pressure_psi) > tol;
          if (f.quantities && f.quantities.pressure) {
            f.quantities.pressure.status = gclash ? "conflict" : "independent";
            f.quantities.pressure.rows = [{ source: "Operator (" + m.operator + ")", value: psi, age_s: age, kind: "operator", note: "in-browser sandbox" }]
              .concat(f.quantities.pressure.rows || []);
          }
          if (gclash && !existingIds["op:gauge"]) {
            existingIds["op:gauge"] = true;
            addedOpContradiction = true;
            addedScore += 3.0;
            f.trust.cards.unshift({
              id: "op:gauge", kind: "operator", weight: 3.0, freshness: 1.0, confidence: 1.0, contribution: 3.0,
              title: "Pressure: the operator's gauge reading disagrees with the screen",
              text: m.operator + " read a gauge at " + psi.toFixed(1) + " psi; SCADA shows " + sc.pressure_psi.toFixed(1) + " psi. Disagreement weight 3.0 (in-browser sandbox).",
              t: m.t
            });
          }
        }
      });
      var nCust = Object.keys(custAddrs).length;
      if (nCust >= 2 && nCust < 3 && f.trust.state === "green") {
        f.trust.info_cards = f.trust.info_cards || [];
        if (!f.trust.info_cards.some(function (c) { return c.id === "customers_watch"; })) {
          f.trust.info_cards.push({
            id: "customers_watch",
            title: nCust + " customers report low pressure (check valves and gauges)",
            text: nCust + " different addresses called about low pressure while SCADA still shows normal pressure. Repeated calls are often the only early sign of a closed isolation valve. Check isolation valves and a downstream pressure gauge; 3 distinct addresses raise Amber automatically.",
            t: now
          });
        }
        if (f.next_check && !f.next_check.primary) {
          f.next_check = {
            primary: {
              id: "customer_calls_watch",
              title: "Check isolation valves and downstream pressure (" + nCust + " customer calls)",
              who: "Operator",
              what: "Check isolation valves along the main and read a downstream hydrant or customer tap pressure gauge near the callers, then enter the reading in psi.",
              why: nCust + " different addresses reported low pressure while SCADA still shows normal tank and pump readings. Repeated calls are often the only sign of a closed valve.",
              effect: "A downstream gauge reading below SCADA confirms a real pressure drop immediately; a 3rd distinct caller raises Amber automatically.",
              enter: { kind: "gauge_psi", pump_id: null },
              urgency: "medium",
              priority: 2
            },
            alternatives: [],
            text: "Check isolation valves and downstream pressure (" + nCust + " customer calls)."
          };
        }
      }
      if (nCust >= 3 && !existingIds["customers"]) {
        existingIds["customers"] = true;
        var cw = Math.min(1.5, 0.5 * nCust);
        addedScore += cw;
        f.trust.cards.push({
          id: "customers", kind: "customer", weight: cw, freshness: 1.0, confidence: 1.0, contribution: cw,
          title: "Customers report low pressure",
          text: nCust + " different addresses called about low pressure while the screen shows normal pressure (in-browser sandbox).",
          t: now
        });
      }
      if (addedScore > 0) {
        f.trust.score = Math.round((f.trust.score + addedScore) * 1000) / 1000;
        var hasNodeCard = f.trust.cards.some(function (c) { return c.kind === "node"; });
        var corroborated = hasNodeCard && existingIds["customers"];
        if (addedOpContradiction) {
          if (f.trust.flags.indexOf("operator_contradiction") < 0) f.trust.flags.push("operator_contradiction");
        }
        if (addedOpContradiction || corroborated || f.trust.score >= 3.0) {
          f.trust.state = "red";
          f.trust.raw_state = "red";
          f.trust.latched = true;
          f.trust.needs_ack = !sandbox.acked;
          if (f.drill && f.drill.metrics && f.drill.metrics.first_red_s == null) {
            if (sandbox.redAtS == null) sandbox.redAtS = Math.round(f.drill.seconds_since_attack || 0);
            f.drill.metrics.first_red_s = sandbox.redAtS;
            f.drill.metrics.final_state = "red";
          }
        } else if (f.trust.score >= 1.0 && f.trust.state === "green") {
          f.trust.state = "amber";
          f.trust.raw_state = "amber";
          f.trust.latched = true;
          f.trust.needs_ack = !sandbox.acked;
        }
      }
    }

    // 2. Layer Lockout Playbook start & step ticks
    if (!f.playbook.active && (sandbox.pbStarted || f.trust.state !== "green")) {
      var by = sandbox.pbStarted ? sandbox.pbStarted.by : "automatic";
      f.playbook = {
        active: true, started_t: (sandbox.pbStarted && sandbox.pbStarted.t) || now, started_by: by,
        elapsed_min: 0, current_phase: "Confirm", start_note: "", disclaimer: PB_DISCLAIMER,
        phases: JSON.parse(JSON.stringify(PB_TEMPLATE)).map(function (ph) { ph.done = false; return ph; })
      };
    }
    if (f.playbook && f.playbook.active && Array.isArray(f.playbook.phases)) {
      var doneCount = 0;
      f.playbook.phases.forEach(function (ph) {
        ph.steps.forEach(function (st) {
          if (sandbox.pbDone[st.id]) {
            st.status = "done";
            st.done_by = sandbox.pbDone[st.id].by;
            st.done_t = sandbox.pbDone[st.id].t;
          }
          if (st.status === "done") doneCount++;
        });
        ph.done = ph.steps.every(function (st) { return st.status === "done"; });
      });
      var curPh = f.playbook.phases.find(function (ph) { return !ph.done; });
      f.playbook.current_phase = curPh ? curPh.name : "Recover";
      if (f.drill && f.drill.metrics) f.drill.metrics.playbook_steps_done = doneCount;
    }

    // 3. Layer acknowledgement
    if (sandbox.acked && f.trust) f.trust.needs_ack = false;

    // 4. Layer hash-chained evidence log entries & live SHA-256 verification
    var ver = computeChain(f._verify);
    f._verify = ver;
    if (f.log) {
      f.log.count = ver.records;
      f.log.head_hash = ver.head_hash;
    }
    if (sandbox.records.length && Array.isArray(f.timeline)) {
      var extra = sandbox.records.slice().reverse().map(function (r) {
        return { type: r.type, source: r.source, time: r.time, ts: r.ts, content: r.content };
      });
      f.timeline = extra.concat(f.timeline);
    }
    if (sandbox.lastChanges.length) {
      f.last_update = { headline: "In-browser sandbox updated (nothing leaves your browser)", changes: sandbox.lastChanges.slice(-3) };
    }
    return f;
  }

  function current(idx) {
    var f = run ? rawCurrent() : JSON.parse(JSON.stringify(idx.live));
    return applySandbox(f);
  }

  var ready = (async function () {
    var idx = await load("index.json");
    var first = q.get("scenario") || "frozen_screen";
    if (first !== "none" && idx.scenarios.some(function (s) { return s.id === first; })) {
      await startRun(first, q.get("op") === "1", 5);
    }
    return idx;
  })();

  window.fetch = async function (input, init) {
    var url = new URL(typeof input === "string" ? input : input.url, location.href);
    if (url.pathname.indexOf("/api/") !== 0) return real(input, init);
    var method = ((init && init.method) || "GET").toUpperCase();
    var body = {};
    try { body = init && init.body ? JSON.parse(init.body) : {}; } catch (e) { body = {}; }
    try {
      var idx = await ready, path = url.pathname;
      if (method === "GET") {
        if (path === "/api/state") return reply(current(idx));
        if (path === "/api/profile") return reply(idx.profile);
        if (path === "/api/drill/scenarios") return reply({ scenarios: idx.scenarios, actions: {} });
        if (path === "/api/log/verify") return reply(current(idx)._verify);
        if (path === "/api/health") {
          return reply({ ok: true, version: idx.version, auth_required: false, demo_config: true, drill_active: !!run,
                         live_armed: false, read_only: true, web_demo: true });
        }
        if (path === "/api/log/export" || path === "/api/log/report") return fail("Downloading the full evidence bundle needs the downloadable version.");
        return fail("Not found", 404);
      }
      if (path === "/api/drill/start") {
        if (!idx.scenarios.some(function (s) { return s.id === body.scenario; })) return fail("unknown scenario", 404);
        await startRun(body.scenario, !!body.operator_script, body.speed);
        return reply({ ok: true });
      }
      if (path === "/api/drill/stop") {
        if (!run) return fail("no drill is running", 409);
        run = null;
        sandbox = freshSandbox();
        return reply({ ok: true });
      }
      if (path === "/api/drill/control") {
        if (!run) return fail("no drill is running", 409);
        tick();
        if (body.speed != null) run.speed = Number(body.speed);
        if (body.running != null) run.running = !!body.running;
        return reply({ ok: true, speed: run.speed, running: run.running });
      }
      if (path === "/api/drill/step") {
        if (!run) return fail("no drill is running", 409);
        tick();
        run.elapsed += Number(url.searchParams.get("seconds") || 30);
        return reply({ ok: true });
      }
      if (path === "/api/manual") {
        var curM = current(idx);
        var who = String(body.operator || "operator").trim() || "operator";
        var kind = String(body.kind || "");
        var maxFt = (idx.profile && idx.profile.tank_height_ft > 0) ? Number(idx.profile.tank_height_ft) : 200;
        if (kind === "tank_level_ft") {
          var lvNum = Number(body.value);
          if (body.value === null || body.value === "" || typeof body.value === "boolean" || !isFinite(lvNum) || lvNum < 0 || lvNum > maxFt) {
            return fail("tank_level_ft must be between 0 and " + maxFt + " ft (tank height)", 422);
          }
        } else if (kind === "gauge_psi") {
          var psiNum = Number(body.value);
          if (body.value === null || body.value === "" || typeof body.value === "boolean" || !isFinite(psiNum) || psiNum < 0 || psiNum > 300) {
            return fail("gauge_psi must be between 0 and 300 psi", 422);
          }
        }
        var item = {
          t: curM.now || 0, kind: kind, value: body.value,
          pump_id: body.pump_id || null, address: body.address || null, operator: who
        };
        sandbox.manual.push(item);
        sandbox.records.push({ type: "manual_reading", source: "operator:" + who, time: curM.now_text || "", ts: item.t, content: item });
        var desc = item.kind === "pump_running" ? (who + " recorded " + item.pump_id + " " + (item.value ? "running" : "stopped"))
          : item.kind === "tank_level_ft" ? (who + " read tank level at " + item.value + " ft")
          : item.kind === "gauge_psi" ? (who + " read gauge at " + item.value + " psi")
          : item.kind === "customer_call" ? ("Added customer call from " + (item.address || "address"))
          : (who + " confirmed flow from " + (item.pump_id || "pump"));
        sandbox.lastChanges.push(desc + " (chained into SHA-256 log).");
        var afterM = current(idx);
        return reply({ ok: true, state: afterM.trust.state, head_hash: afterM.log.head_hash });
      }
      if (path === "/api/playbook/start") {
        var curP = current(idx);
        var byP = String(body.operator || "operator").trim() || "operator";
        sandbox.pbStarted = { by: byP, t: curP.now || 0 };
        sandbox.records.push({ type: "playbook_started", source: "operator:" + byP, time: curP.now_text || "", ts: curP.now || 0, content: { manual: true } });
        sandbox.lastChanges.push("Lockout Playbook started by " + byP + ".");
        return reply({ ok: true });
      }
      if (path.indexOf("/api/playbook/step/") === 0) {
        var sid = decodeURIComponent(path.slice("/api/playbook/step/".length));
        var curS = current(idx);
        var byS = String(body.operator || "operator").trim() || "operator";
        var stepText = findStepText(sid, curS.playbook);
        sandbox.pbDone[sid] = { by: byS, t: curS.now || 0 };
        sandbox.records.push({
          type: "playbook_step", source: "operator:" + byS, time: curS.now_text || "", ts: curS.now || 0,
          content: { step: sid, text: stepText }
        });
        sandbox.lastChanges.push("Playbook step " + sid + " checked off by " + byS + " (added to SHA-256 log).");
        return reply({ ok: true, step: sid });
      }
      if (path === "/api/ack") {
        var curA = current(idx);
        var byA = String(body.operator || "operator").trim() || "operator";
        sandbox.acked = { by: byA, t: curA.now || 0 };
        sandbox.records.push({
          type: "acknowledged", source: "operator:" + byA, time: curA.now_text || "", ts: curA.now || 0,
          content: { state: curA.trust.state }
        });
        sandbox.lastChanges.push("Trust state acknowledged by " + byA + ".");
        return reply({ ok: true });
      }
      return fail(NOT_HERE);                        // custom fault injection and site setup need the local server
    } catch (e) {
      return fail(e && e.message ? e.message : "The web demo hit a problem.", 500);
    }
  };
})();
