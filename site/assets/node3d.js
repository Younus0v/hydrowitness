/* Witness Node v3. Load one local, compressed mesh when its section approaches.
 * Four indexed groups, one per layer. The exploded still is the initial and
 * fallback view, including for missing data, context loss or disabled scripts. */
(function () {
  "use strict";
  const wrap = document.getElementById("node3d");
  if (!wrap) return;
  const canvas = wrap.querySelector("canvas");
  const poster = wrap.querySelector("img");
  const hint = wrap.querySelector(".node3d-hint");
  const actions = wrap.querySelector(".node3d-acts");
  const caption = wrap.querySelector(".node3d-cap");
  const explode = wrap.querySelector("[data-act=explode]");
  const board = wrap.querySelector("[data-act=board]");
  const guide = wrap.querySelector("#board-guide");
  const marker = wrap.querySelector(".board-marker");
  const markerLabel = marker.querySelector("span");
  const tabs = Array.from(guide.querySelectorAll("[data-part]"));
  // Model-space anchors, using the exporter's (x, z, -y) convention.
  const parts = [
    { label: "Accelerometer", point: [.863, -.0795, -.59],
      text: "The accelerometer samples vibration along three axes about 1,000 times a second. A running motor shakes the housing." },
    { label: "Microphone", point: [1.096, -.0645, .419],
      text: "The microphone samples sound 16,000 times a second. Its signal helps distinguish a running motor from vibration nearby." },
    { label: "ESP32", point: [-1.076, -.028, .38],
      text: "The ESP32 compares sound and vibration with the motor’s baseline. It sends a running or stopped reading to HydroWitness." }
  ];
  let selected = 0;
  let inspecting = false;
  const spin = wrap.querySelector("[data-act=spin]");
  const reset = wrap.querySelector("[data-act=reset]");
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");

  const vert = `
    attribute vec3 position;
    attribute vec3 normal;
    attribute float material;
    uniform mat4 projection;
    uniform mat4 rotation;
    uniform float distanceToEye;
    uniform float lift;
    uniform vec4 palette[16];
    varying vec3 N;
    varying vec3 V;
    varying vec4 surface;
    varying float glow;
    void main() {
      vec3 p = position * .0001;
      p.y += lift;
      vec4 world = rotation * vec4(p,1.);
      N = mat3(rotation) * normal;
      V = vec3(0.,0.,distanceToEye) - world.xyz;
      surface = palette[int(material + .5)];
      glow = abs(material-13.) < .1 ? .7 : 0.;
      world.z -= distanceToEye;
      gl_Position = projection * world;
    }`;
  const frag = `
    precision highp float;
    varying vec3 N;
    varying vec3 V;
    varying vec4 surface;
    varying float glow;
    float glint(vec3 r,vec3 dir,float power) {
      return pow(max(dot(r,normalize(dir)),0.),power);
    }
    void main() {
      vec3 n = normalize(N);
      vec3 v = normalize(V);
      vec3 r = reflect(-v,n);
      float s = surface.a;
      float fr = pow(1. - clamp(dot(n,v),0.,1.),3.);
      float key = max(dot(normalize(vec3(-.78,.85,.42)),n),0.);
      float fill = max(dot(normalize(vec3(1.,.4,.3)),n),0.);
      float hemi = .5+.5*n.y;
      vec3 light = mix(vec3(.53,.73,.93),vec3(1.),hemi)*(.52+.42*hemi+.38*key+.16*fill);
      float card = glint(r, vec3(-.88,.8,-.4), 12.)*.53
                 + glint(r, vec3(.8,1.,.3), 18.)*.33
                 + glint(r, vec3(-.8,.25,1.), 25.)*.31;
      float edge = glint(r,vec3(.42,.21,-.9), 5.)*fr;
      float grain = fract(sin(dot(floor(gl_FragCoord.xy),vec2(12.9898,78.233)))*43758.5453)-.5;
      vec3 col = surface.rgb*(light + glow) + s*(card*vec3(.86,.93,1.) + (.48*edge+.09*fr)*vec3(.59,.8,1.));
      gl_FragColor = vec4(col + grain*.013,1.);
    }`;
  // sRGB studio albedo and reflection strength for the 16 mesh materials.
  const palette = [
    .20,.24,.29,.48, .04,.34,.82,.41, .76,.53,.25,.8, .12,.17,.22,.3,
    .053,.069,.087,.07, .035,.28,.285,.22, .097,.136,.18,.25, .65,.73,.80,.74,
    .033,.092,.126,.7, .64,.72,.80,.24, .074,.082,.108,.09, .016,.027,.038,.025,
    .043,.535,1.,.21, .28,.67,1.,.2, .90,.95,1.,.06, .06,.42,.47,.57
  ];

  // Minimal 4x4 matrix math
  function mul(a, b) {
    var o = new Float32Array(16);
    for (var r = 0; r < 4; r++) {
      for (var c = 0; c < 4; c++) {
        o[c * 4 + r] = a[r]*b[c*4] + a[4+r]*b[c*4+1] + a[8+r]*b[c*4+2] + a[12+r]*b[c*4+3];
      }
    }
    return o;
  }
  function persp(fov, asp, near, far) {
    var f = 1 / Math.tan(fov / 2), nf = 1 / (near - far);
    return new Float32Array([f/asp,0,0,0, 0,f,0,0, 0,0,(far+near)*nf,-1, 0,0,2*far*near*nf,0]);
  }
  function rotY(a) {
    var c = Math.cos(a), s = Math.sin(a);
    return new Float32Array([c,0,-s,0, 0,1,0,0, s,0,c,0, 0,0,0,1]);
  }
  function rotX(a) {
    var c = Math.cos(a), s = Math.sin(a);
    return new Float32Array([1,0,0,0, 0,c,s,0, 0,-s,c,0, 0,0,0,1]);
  }


  // Two uint32 counts, packed vertices (3 int16 position, 3 int8 normal,
  // uint8 material) and uint16 triangle indices per group, all little-endian.
  function upload(gl, bytes) {
    const groups = [];
    const view = new DataView(bytes);
    let p = 0;
    function buffer(target, length) {
      const data = new Uint8Array(bytes, p, length);
      const out = gl.createBuffer();
      gl.bindBuffer(target, out);
      gl.bufferData(target, data, gl.STATIC_DRAW);
      p += length;
      return out;
    }
    for (let i = 0; i < 4; i++) {
      const n = view.getUint32(p, true);
      const count = view.getUint32(p + 4, true);
      p += 8;
      const vertices = buffer(gl.ARRAY_BUFFER, n * 10);
      const indices = buffer(gl.ELEMENT_ARRAY_BUFFER, count * 2);
      groups.push({vertices, indices, count});
    }
    if (bytes.byteLength !== p) throw Error("Incomplete Witness Node mesh");
    return groups;
  }

  function pipeline(gl) {
    const program = gl.createProgram();
    function attach(type, src) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, src);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(shader));
      gl.attachShader(program, shader);
      gl.deleteShader(shader);
    }
    attach(gl.VERTEX_SHADER, vert);
    attach(gl.FRAGMENT_SHADER, frag);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
    gl.useProgram(program);
    gl.enable(gl.DEPTH_TEST);
    gl.enable(gl.CULL_FACE);
    const uniform = name => gl.getUniformLocation(program, name);
    gl.uniform4fv(uniform("palette[0]"), palette);
    const bindings = ["position", "normal", "material"].map(name => {
      const loc = gl.getAttribLocation(program, name);
      gl.enableVertexAttribArray(loc);
      return loc;
    });
    return {
      bindings,
      projection: uniform("projection"),
      rotation: uniform("rotation"),
      lift: uniform("lift"),
      distance: uniform("distanceToEye")
    };
  }

  let active = false;
  let visible = false;
  let gl, locations, groups, mesh;
  let dragging = false;
  let auto = false;
  let open = false;
  let targetYaw = -.56, targetPitch = .52;
  let yaw = targetYaw, pitch = targetPitch, spread = 0;
  let pending = 0, prev = 0;
  const lift = [-1.65, -.18, .963, 1.685];
  const boardLift = .2;

  // Project the selected component with the same camera that draws the mesh.
  function locatePart(rotation, projection, distance) {
    const [x, y, z] = parts[selected].point;
    const axis = i => rotation[i]*x + rotation[i+4]*(y+boardLift) + rotation[i+8]*z;
    const depth = distance - axis(2);
    const left = .5 + .5 * projection[0] * axis(0) / depth;
    const top = .5 - .5 * projection[5] * axis(1) / depth;
    const width = canvas.clientWidth;
    const room = (selected === 0 ? top : 1 - top) * canvas.clientHeight;
    const labelHeight = markerLabel.offsetHeight;
    marker.style.left = (100 * left) + "%";
    marker.style.top = (100 * top) + "%";
    // Keep labels on the same side during a full rotation and inside the canvas.
    marker.classList.toggle("below", selected !== 0);
    marker.style.setProperty("--room", (room - labelHeight - 9) + "px");
    marker.style.setProperty("--pin-x", (left * width) + "px");
    marker.style.setProperty("--pin-width", width + "px");
  }

  function changed() {
    if (active && visible && !pending && !document.hidden) pending = requestAnimationFrame(frame);
  }
  function frame(now) {
    pending = 0;
    if (!active || !visible || document.hidden) return;
    const dt = Math.min(.05, Math.max(.001, (now - prev) / 1000));
    prev = now;
    if (auto && !dragging) targetYaw += dt * .38;
    const factor = reduced.matches || dragging ? 1 : 1 - Math.exp(-dt * 11);
    yaw += (targetYaw - yaw) * factor;
    pitch += (targetPitch - pitch) * factor;
    spread += (Number(open) - spread) * (reduced.matches ? 1 : 1 - Math.exp(-dt * 7.7));

    const ratio = Math.min(2, devicePixelRatio || 1);
    const width = Math.max(1, Math.round(canvas.clientWidth * ratio));
    const height = Math.max(1, Math.round(canvas.clientHeight * ratio));
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
      gl.viewport(0, 0, width, height);
    }
    const aspect = width / height;
    const fov = .37;
    const vertical = 6.55 + spread * 2.75 + Math.max(0, pitch - .52) * 1.5;
    const size = inspecting ? Math.max(5.2, 5.2 / aspect) : Math.max(vertical, 7.35 / aspect);
    const distance = size / (2 * Math.tan(fov * .5));
    const projection = persp(fov, aspect, distance - 6, distance + 6);
    const rotation = mul(rotX(pitch), rotY(yaw));
    if (inspecting) locatePart(rotation, projection, distance);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.uniformMatrix4fv(locations.projection, false, projection);
    gl.uniformMatrix4fv(locations.rotation, false, rotation);
    gl.uniform1f(locations.distance, distance);
    const [pos, normal, material] = locations.bindings;
    groups.forEach(({vertices, indices, count}, i) => {
      if (inspecting ? i !== 1 : i === 1 && spread < .001) return;
      gl.uniform1f(locations.lift, inspecting ? boardLift : spread * lift[i]);
      gl.bindBuffer(gl.ARRAY_BUFFER, vertices);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indices);
      gl.vertexAttribPointer(pos, 3, gl.SHORT, false, 10, 0);
      gl.vertexAttribPointer(normal, 3, gl.BYTE, true, 10, 6);
      gl.vertexAttribPointer(material, 1, gl.UNSIGNED_BYTE, false, 10, 9);
      gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_SHORT, 0);
    });
    if (auto || Math.abs(yaw-targetYaw) + Math.abs(pitch-targetPitch) + Math.abs(spread-Number(open)) > .0002) changed();
  }
  function setSpin(on) {
    auto = on;
    spin.setAttribute("aria-pressed", String(auto));
    spin.textContent = auto ? "Pause spin" : "Auto-rotate";
    changed();
  }
  function setOpen(on) {
    open = on;
    explode.setAttribute("aria-pressed", String(open));
    explode.textContent = open ? "Assemble view" : "Explode view";
    changed();
  }
  function rotate(dx, dy) {
    setSpin(false);
    targetYaw += dx;
    targetPitch = Math.max(inspecting ? .85 : -.85, Math.min(inspecting ? 1.53 : 1.36, targetPitch + dy));
    changed();
  }
  function selectPart(index) {
    selected = index;
    tabs.forEach((tab, i) => tab.setAttribute("aria-pressed", String(i === index)));
    markerLabel.textContent = parts[index].label;
    guide.querySelector("p").textContent = parts[index].text;
    changed();
  }
  function showBoard(on) {
    inspecting = on;
    setSpin(false);
    guide.hidden = marker.hidden = !on;
    hint.hidden = on;
    board.setAttribute("aria-expanded", String(on));
    board.textContent = on ? "Close guide" : "Board guide";
    caption.textContent = on ? "Sensing board · DFM concept layout" : "Witness Node · IP65 Enclosure Target (OpenSCAD / STL)";
    explode.textContent = on ? "Explode view" : open ? "Assemble view" : "Explode view";
    explode.setAttribute("aria-pressed", String(!on && open));
    if (on) {
      yaw = targetYaw = -.21;
      pitch = targetPitch = 1.14;
      selectPart(selected);
    } else {
      yaw = targetYaw = -.56;
      pitch = targetPitch = .52;
    }
    changed();
  }
  tabs.forEach((tab, i) => tab.addEventListener("click", () => selectPart(i)));
  board.onclick = () => showBoard(!inspecting);
  document.addEventListener("keydown", event => {
    // WebKit can leave focus on the page body after a pointer click.
    if (event.key === "Escape" && inspecting &&
        (wrap.contains(event.target) || (visible && event.target === document.body))) {
      showBoard(false);
      board.focus({preventScroll:true});
    }
  });
  reset.onclick = () => {
    if (inspecting) showBoard(false);
    setSpin(false);
    setOpen(false);
    targetYaw = Math.round((yaw + .56) / (2*Math.PI)) * 2*Math.PI - .56;
    targetPitch = .52;
  };
  spin.onclick = () => setSpin(!auto);
  explode.onclick = () => {
    const next = inspecting || !open;
    if (inspecting) showBoard(false);
    setOpen(next);
  };
  canvas.addEventListener("keydown", event => {
    const step = {ArrowLeft:[-.22,0], ArrowRight:[.22,0], ArrowUp:[0,.15], ArrowDown:[0,-.15]}[event.key];
    if (!step) return;
    event.preventDefault();
    rotate(...step);
  });
  let x, y;
  canvas.addEventListener("pointerdown", event => {
    if (!event.isPrimary || event.button !== 0) return;
    dragging = true;
    x = event.clientX;
    y = event.clientY;
    canvas.setPointerCapture(event.pointerId);
    setSpin(false);
  });
  canvas.addEventListener("pointermove", event => {
    if (!dragging || !event.isPrimary) return;
    rotate((event.clientX - x) * .009, (event.clientY - y) * .007);
    x = event.clientX;
    y = event.clientY;
  });
  canvas.addEventListener("lostpointercapture", () => { dragging = false; });
  reduced.addEventListener("change", () => setSpin(false));
  document.addEventListener("visibilitychange", changed);
  window.addEventListener("pageshow", changed);
  if (window.ResizeObserver) new ResizeObserver(changed).observe(wrap);
  else window.addEventListener("resize", changed);

  function fallback() {
    active = false;
    if (inspecting) showBoard(false);
    canvas.hidden = actions.hidden = hint.hidden = true;
    poster.hidden = false;
    caption.textContent = "3D view unavailable. Showing the exploded concept.";
    wrap.setAttribute("aria-busy", "false");
  }
  function ready() {
    locations = pipeline(gl);
    groups = upload(gl, mesh);
    active = true;
    canvas.hidden = actions.hidden = hint.hidden = false;
    poster.hidden = true;
    caption.textContent = "Witness Node v3 · Concept model";
    wrap.setAttribute("aria-busy", "false");
    changed();
  }
  canvas.addEventListener("webglcontextlost", e => { e.preventDefault(); fallback(); });
  canvas.addEventListener("webglcontextrestored", () => {
    if (!mesh) return;
    try { ready(); } catch { fallback(); }
  });
  async function start() {
    try {
      if (!window.DecompressionStream) return fallback();
      gl = canvas.getContext("webgl", {alpha:true, antialias:true, powerPreference:"low-power"});
      if (!gl) return fallback();
      wrap.setAttribute("aria-busy","true");
      caption.textContent = "Loading the 3D model…";
      const response = await fetch("assets/witness.bin");
      if (!response.ok) return fallback();
      const data = response.body.pipeThrough(new DecompressionStream("gzip"));
      mesh = await new Response(data).arrayBuffer();
      ready();
    } catch {
      fallback();
    }
  }
  if ("IntersectionObserver" in window) {
    const lazy = new IntersectionObserver(entries => {
      if (!entries[0].isIntersecting) return;
      lazy.disconnect();
      start();
    }, { rootMargin:"500px" });
    lazy.observe(wrap);
    new IntersectionObserver(entries => {
      visible = entries[0].isIntersecting;
      changed();
    }).observe(wrap);
  } else {
    visible = true;
    start();
  }
})();
