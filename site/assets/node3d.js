/* Self-hosted 360-degree WebGL 3D viewer for the HydroWitness Witness Node v3 enclosure concept.
 * Zero external dependencies, zero network calls; falls back to static CAD WebP if WebGL is unavailable. */
(function () {
  "use strict";
  var wrap = document.getElementById("node3d");
  if (!wrap) return;
  var canvas = wrap.querySelector("canvas");
  var fallback = wrap.querySelector(".node3d-fallback");
  if (!canvas) return;

  var gl = canvas.getContext("webgl", { antialias: true, alpha: true, preserveDrawingBuffer: true }) ||
           canvas.getContext("experimental-webgl", { antialias: true, alpha: true, preserveDrawingBuffer: true });
  if (!gl) {
    canvas.hidden = true;
    if (fallback) fallback.hidden = false;
    return;
  }

  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var VS = [
    "attribute vec3 aPos;",
    "attribute vec3 aNorm;",
    "attribute vec3 aCol;",
    "attribute float aSpec;",
    "uniform mat4 uMvp;",
    "uniform mat4 uModel;",
    "uniform vec3 uOffset;",
    "varying vec3 vNorm;",
    "varying vec3 vWorld;",
    "varying vec3 vCol;",
    "varying float vSpec;",
    "void main(){",
    "  vec4 w = uModel * vec4(aPos + uOffset, 1.0);",
    "  vWorld = w.xyz;",
    "  vNorm = normalize((uModel * vec4(aNorm, 0.0)).xyz);",
    "  vCol = aCol;",
    "  vSpec = aSpec;",
    "  gl_Position = uMvp * vec4(aPos + uOffset, 1.0);",
    "}"
  ].join("\n");

  var FS = [
    "precision mediump float;",
    "varying vec3 vNorm;",
    "varying vec3 vWorld;",
    "varying vec3 vCol;",
    "varying float vSpec;",
    "uniform vec3 uEye;",
    "void main(){",
    "  vec3 n = normalize(vNorm);",
    "  vec3 v = normalize(uEye - vWorld);",
    "  vec3 lKey = normalize(vec3(2.8, 4.4, 3.2));",
    "  vec3 lFill = normalize(vec3(-3.2, 1.8, -2.0));",
    "  vec3 lRim = normalize(vec3(-0.6, 2.2, -3.8));",
    "  float dKey = max(dot(n, lKey), 0.0);",
    "  float dFill = max(dot(n, lFill), 0.0);",
    "  float hemi = 0.5 + 0.5 * n.y;",
    "  vec3 amb = mix(vec3(0.24, 0.27, 0.31), vec3(0.56, 0.61, 0.66), hemi);",
    "  vec3 hKey = normalize(lKey + v);",
    "  float spec = pow(max(dot(n, hKey), 0.0), mix(18.0, 56.0, vSpec)) * mix(0.14, 0.55, vSpec);",
    "  float rim = pow(1.0 - max(dot(n, v), 0.0), 3.0) * max(dot(n, lRim) * 0.5 + 0.5, 0.0) * 0.22;",
    "  vec3 col = vCol * (amb * 0.68 + dKey * 0.78 + dFill * 0.26) + vec3(spec) + vec3(0.55, 0.78, 0.96) * rim;",
    "  gl_FragColor = vec4(col, 1.0);",
    "}"
  ].join("\n");

  function compile(type, src) {
    var s = gl.createShader(type);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    return s;
  }
  var prog = gl.createProgram();
  gl.attachShader(prog, compile(gl.VERTEX_SHADER, VS));
  gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, FS));
  gl.linkProgram(prog);
  gl.useProgram(prog);

  // Geometry builder supporting beveled boxes and cylinders separated into 3 animated parts:
  // 0 = base + internals, 1 = removable top lid, 2 = snap-in teal bezel
  function makeGroup() { return { pos: [], norm: [], col: [], spec: [] }; }
  var groups = [makeGroup(), makeGroup(), makeGroup()];

  function pushTri(g, a, b, c, n, rgb, sp) {
    var pts = [a, b, c];
    for (var i = 0; i < 3; i++) {
      g.pos.push(pts[i][0], pts[i][1], pts[i][2]);
      g.norm.push(n[0], n[1], n[2]);
      g.col.push(rgb[0], rgb[1], rgb[2]);
      g.spec.push(sp);
    }
  }
  function pushQuad(g, a, b, c, d, n, rgb, sp) {
    pushTri(g, a, b, c, n, rgb, sp);
    pushTri(g, a, c, d, n, rgb, sp);
  }
  function norm3(v) {
    var l = Math.hypot(v[0], v[1], v[2]) || 1;
    return [v[0] / l, v[1] / l, v[2] / l];
  }
  function addBox(gi, cx, cy, cz, sx, sy, sz, rgb, sp) {
    var g = groups[gi], hx = sx / 2, hy = sy / 2, hz = sz / 2;
    var x0 = cx - hx, x1 = cx + hx, y0 = cy - hy, y1 = cy + hy, z0 = cz - hz, z1 = cz + hz;
    pushQuad(g, [x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1], [0,0,1], rgb, sp);
    pushQuad(g, [x1,y0,z0],[x0,y0,z0],[x0,y1,z0],[x1,y1,z0], [0,0,-1], rgb, sp);
    pushQuad(g, [x0,y1,z1],[x1,y1,z1],[x1,y1,z0],[x0,y1,z0], [0,1,0], rgb, sp);
    pushQuad(g, [x0,y0,z0],[x1,y0,z0],[x1,y0,z1],[x0,y0,z1], [0,-1,0], rgb, sp);
    pushQuad(g, [x1,y0,z1],[x1,y0,z0],[x1,y1,z0],[x1,y1,z1], [1,0,0], rgb, sp);
    pushQuad(g, [x0,y0,z0],[x0,y0,z1],[x0,y1,z1],[x0,y1,z0], [-1,0,0], rgb, sp);
  }
  // Chamfered box (beveled top & bottom edges for machined enclosure look)
  function addChamferBox(gi, cx, cy, cz, sx, sy, sz, bev, rgb, sp) {
    var g = groups[gi], hx = sx / 2, hy = sy / 2, hz = sz / 2;
    var ix = hx - bev, iy = hy - bev, iz = hz - bev;
    // Main vertical faces
    pushQuad(g, [cx-ix,cy-iy,cz+hz],[cx+ix,cy-iy,cz+hz],[cx+ix,cy+iy,cz+hz],[cx-ix,cy+iy,cz+hz], [0,0,1], rgb, sp);
    pushQuad(g, [cx+ix,cy-iy,cz-hz],[cx-ix,cy-iy,cz-hz],[cx-ix,cy+iy,cz-hz],[cx+ix,cy+iy,cz-hz], [0,0,-1], rgb, sp);
    pushQuad(g, [cx+hx,cy-iy,cz+iz],[cx+hx,cy-iy,cz-iz],[cx+hx,cy+iy,cz-iz],[cx+hx,cy+iy,cz+iz], [1,0,0], rgb, sp);
    pushQuad(g, [cx-hx,cy-iy,cz-iz],[cx-hx,cy-iy,cz+iz],[cx-hx,cy+iy,cz+iz],[cx-hx,cy+iy,cz-iz], [-1,0,0], rgb, sp);
    // Top and bottom flat faces
    pushQuad(g, [cx-ix,cy+hy,cz+iz],[cx+ix,cy+hy,cz+iz],[cx+ix,cy+hy,cz-iz],[cx-ix,cy+hy,cz-iz], [0,1,0], rgb, sp);
    pushQuad(g, [cx-ix,cy-hy,cz-iz],[cx+ix,cy-hy,cz-iz],[cx+ix,cy-hy,cz+iz],[cx-ix,cy-hy,cz+iz], [0,-1,0], rgb, sp);
    // 4 Vertical corner chamfers
    var s2 = 0.7071;
    pushQuad(g, [cx+ix,cy-iy,cz+hz],[cx+hx,cy-iy,cz+iz],[cx+hx,cy+iy,cz+iz],[cx+ix,cy+iy,cz+hz], [s2,0,s2], rgb, sp);
    pushQuad(g, [cx+hx,cy-iy,cz-iz],[cx+ix,cy-iy,cz-hz],[cx+ix,cy+iy,cz-hz],[cx+hx,cy+iy,cz-iz], [s2,0,-s2], rgb, sp);
    pushQuad(g, [cx-ix,cy-iy,cz-hz],[cx-hx,cy-iy,cz-iz],[cx-hx,cy+iy,cz-iz],[cx-ix,cy+iy,cz-hz], [-s2,0,-s2], rgb, sp);
    pushQuad(g, [cx-hx,cy-iy,cz+iz],[cx-ix,cy-iy,cz+hz],[cx-ix,cy+iy,cz+hz],[cx-hx,cy+iy,cz+iz], [-s2,0,s2], rgb, sp);
    // Top edge bevels
    pushQuad(g, [cx-ix,cy+iy,cz+hz],[cx+ix,cy+iy,cz+hz],[cx+ix,cy+hy,cz+iz],[cx-ix,cy+hy,cz+iz], [0,s2,s2], rgb, sp);
    pushQuad(g, [cx+ix,cy+iy,cz-hz],[cx-ix,cy+iy,cz-hz],[cx-ix,cy+hy,cz-iz],[cx+ix,cy+hy,cz-iz], [0,s2,-s2], rgb, sp);
    pushQuad(g, [cx+hx,cy+iy,cz+iz],[cx+hx,cy+iy,cz-iz],[cx+ix,cy+hy,cz-iz],[cx+ix,cy+hy,cz+iz], [s2,s2,0], rgb, sp);
    pushQuad(g, [cx-hx,cy+iy,cz-iz],[cx-hx,cy+iy,cz+iz],[cx-ix,cy+hy,cz+iz],[cx-ix,cy+hy,cz-iz], [-s2,s2,0], rgb, sp);
    // Bottom edge bevels
    pushQuad(g, [cx-ix,cy-hy,cz+iz],[cx+ix,cy-hy,cz+iz],[cx+ix,cy-iy,cz+hz],[cx-ix,cy-iy,cz+hz], [0,-s2,s2], rgb, sp);
    pushQuad(g, [cx+ix,cy-hy,cz-iz],[cx-ix,cy-hy,cz-iz],[cx-ix,cy-iy,cz-hz],[cx+ix,cy-iy,cz-hz], [0,-s2,-s2], rgb, sp);
    pushQuad(g, [cx+ix,cy-hy,cz+iz],[cx+ix,cy-hy,cz-iz],[cx+hx,cy-iy,cz-iz],[cx+hx,cy-iy,cz+iz], [s2,-s2,0], rgb, sp);
    pushQuad(g, [cx-ix,cy-hy,cz-iz],[cx-ix,cy-hy,cz+iz],[cx-hx,cy-iy,cz+iz],[cx-hx,cy-iy,cz-iz], [-s2,-s2,0], rgb, sp);
    // 8 Corner triangles
    var s3 = 0.5774;
    pushTri(g, [cx+ix,cy+iy,cz+hz],[cx+hx,cy+iy,cz+iz],[cx+ix,cy+hy,cz+iz], [s3,s3,s3], rgb, sp);
    pushTri(g, [cx+hx,cy+iy,cz-iz],[cx+ix,cy+iy,cz-hz],[cx+ix,cy+hy,cz-iz], [s3,s3,-s3], rgb, sp);
    pushTri(g, [cx-ix,cy+iy,cz-hz],[cx-hx,cy+iy,cz-iz],[cx-ix,cy+hy,cz-iz], [-s3,s3,-s3], rgb, sp);
    pushTri(g, [cx-hx,cy+iy,cz+iz],[cx-ix,cy+iy,cz+hz],[cx-ix,cy+hy,cz+iz], [-s3,s3,s3], rgb, sp);
    pushTri(g, [cx+hx,cy-iy,cz+iz],[cx+ix,cy-iy,cz+hz],[cx+ix,cy-hy,cz+iz], [s3,-s3,s3], rgb, sp);
    pushTri(g, [cx+ix,cy-iy,cz-hz],[cx+hx,cy-iy,cz-iz],[cx+ix,cy-hy,cz-iz], [s3,-s3,-s3], rgb, sp);
    pushTri(g, [cx-hx,cy-iy,cz-iz],[cx-ix,cy-iy,cz-hz],[cx-ix,cy-hy,cz-iz], [-s3,-s3,-s3], rgb, sp);
    pushTri(g, [cx-ix,cy-iy,cz+hz],[cx-hx,cy-iy,cz+iz],[cx-ix,cy-hy,cz+iz], [-s3,-s3,s3], rgb, sp);
  }
  function addCyl(gi, cx, cy, cz, rad, h, segs, rgb, sp) {
    var g = groups[gi], y0 = cy - h / 2, y1 = cy + h / 2;
    for (var i = 0; i < segs; i++) {
      var a0 = (i / segs) * Math.PI * 2, a1 = ((i + 1) / segs) * Math.PI * 2;
      var c0 = Math.cos(a0), s0 = Math.sin(a0), c1 = Math.cos(a1), s1 = Math.sin(a1);
      var n = norm3([c0 + c1, 0, s0 + s1]);
      var p00 = [cx + c0 * rad, y0, cz + s0 * rad], p10 = [cx + c1 * rad, y0, cz + s1 * rad];
      var p11 = [cx + c1 * rad, y1, cz + s1 * rad], p01 = [cx + c0 * rad, y1, cz + s0 * rad];
      pushQuad(g, p00, p10, p11, p01, n, rgb, sp);
      pushTri(g, [cx, y1, cz], p01, p11, [0, 1, 0], rgb, sp);
      pushTri(g, [cx, y0, cz], p10, p00, [0, -1, 0], rgb, sp);
    }
  }

  // Palette matching HydroWitness v3 matte charcoal + HydroWitness teal + real PCB hardware
  var BODY = [0.19, 0.21, 0.23];
  var BODY_DARK = [0.11, 0.13, 0.15];
  var TEAL = [0.11, 0.53, 0.53];
  var TEAL_HI = [0.18, 0.64, 0.64];
  var PCB_ESP = [0.09, 0.36, 0.31];
  var PCB_MPU = [0.16, 0.38, 0.84];
  var PCB_MIC = [0.30, 0.24, 0.56];
  var METAL = [0.64, 0.69, 0.74];
  var GOLD = [0.80, 0.68, 0.32];
  var LENS = [0.22, 0.29, 0.35];

  // ---- GROUP 0: Lower Enclosure Base + Internal Electronics ----
  // Hollow walls + thickened 3.5mm rigid vibration floor
  var W = 2.36, D = 1.56, BH = 0.54, WT = 0.11;
  addBox(0, 0, -BH / 2 + 0.055, 0, W - 0.08, 0.11, D - 0.08, BODY, 0.18); // Rigid bottom floor
  addChamferBox(0, 0, 0, D / 2 - WT / 2, W, BH, WT, 0.03, BODY, 0.2);     // Front wall
  addChamferBox(0, 0, 0, -D / 2 + WT / 2, W, BH, WT, 0.03, BODY, 0.2);    // Back wall
  addChamferBox(0, -W / 2 + WT / 2, 0, 0, WT, BH, D - WT * 1.4, 0.03, BODY, 0.2); // Left wall
  addChamferBox(0, W / 2 - WT / 2, 0, 0, WT, BH, D - WT * 1.4, 0.03, BODY, 0.2);  // Right wall
  // 4 internal corner M3 screw posts
  var px = W / 2 - 0.20, pz = D / 2 - 0.20;
  [[-px,-pz],[px,-pz],[-px,pz],[px,pz]].forEach(function (p) {
    addCyl(0, p[0], 0.01, p[1], 0.075, BH - 0.06, 14, BODY_DARK, 0.2);
  });
  // Internal structural rib separating ESP32 & vibration floor bay
  addBox(0, -0.02, -0.15, 0, 0.08, 0.14, D - 0.24, BODY_DARK, 0.15);
  // Front HydroWitness Teal raised badge (clean industrial beveled nameplate)
  addChamferBox(0, -0.16, -0.02, D / 2 + 0.024, 1.38, 0.27, 0.052, 0.02, TEAL, 0.36);
  addChamferBox(0, -0.68, -0.02, D / 2 + 0.053, 0.16, 0.15, 0.014, 0.005, TEAL_HI, 0.45);
  addBox(0, -0.02, 0.01, D / 2 + 0.052, 0.92, 0.032, 0.012, TEAL_HI, 0.45);
  addBox(0, -0.12, -0.06, D / 2 + 0.052, 0.62, 0.022, 0.012, TEAL_HI, 0.45);
  // Side USB-C port cutout & acoustic mic port on right wall
  addBox(0, W / 2 + 0.005, -0.09, -0.26, 0.02, 0.07, 0.20, BODY_DARK, 0.1);
  addBox(0, W / 2 + 0.005, -0.06, 0.34, 0.02, 0.09, 0.09, BODY_DARK, 0.1);

  // Internal Component 1: ESP32 DevKit V1 (left/front-left bay)
  addBox(0, -0.26, -0.13, 0.28, 1.18, 0.055, 0.54, PCB_ESP, 0.32);
  addBox(0, -0.64, -0.07, 0.28, 0.36, 0.065, 0.36, METAL, 0.85);   // RF shield can
  addBox(0, 0.26, -0.09, 0.28, 0.14, 0.05, 0.16, METAL, 0.85);    // Micro-USB / USB-C
  addBox(0, -0.26, -0.09, 0.52, 1.06, 0.045, 0.045, BODY_DARK, 0.2); // Header pins
  addBox(0, -0.26, -0.09, 0.04, 1.06, 0.045, 0.045, BODY_DARK, 0.2);

  // Internal Component 2: 3-axis 1 kHz vibration sensor module (rigidly mounted on floor)
  addBox(0, 0.32, -0.14, -0.24, 0.46, 0.055, 0.36, PCB_MPU, 0.38);
  addBox(0, 0.32, -0.10, -0.24, 0.12, 0.03, 0.12, BODY_DARK, 0.25); // QFN MEMS IC
  addBox(0, 0.52, -0.10, -0.24, 0.04, 0.05, 0.28, GOLD, 0.85);      // I2C pin strip

  // Internal Component 3: 16 kHz digital acoustic sensing module (near right-side acoustic port)
  addBox(0, 0.86, -0.13, 0.26, 0.28, 0.05, 0.32, PCB_MIC, 0.35);
  addBox(0, 0.86, -0.09, 0.26, 0.12, 0.03, 0.10, METAL, 0.85);

  // Internal Component 4: Active piezo buzzer (back-left corner, isolated from mic)
  addCyl(0, -0.82, -0.08, -0.34, 0.17, 0.20, 18, BODY_DARK, 0.3);
  addCyl(0, -0.82, 0.025, -0.34, 0.04, 0.01, 12, METAL, 0.6);

  // ---- GROUP 1: Removable Top Lid with Hose-Clamp Channel ----
  var LY = BH / 2 + 0.10;
  addChamferBox(1, 0, LY, 0, W, 0.20, D, 0.035, BODY, 0.22);
  // Two parallel hose-clamp guide ribs down center of lid
  addChamferBox(1, -0.19, LY + 0.12, 0, 0.075, 0.065, D - 0.08, 0.015, BODY, 0.26);
  addChamferBox(1, 0.19, LY + 0.12, 0, 0.075, 0.065, D - 0.08, 0.015, BODY, 0.26);
  // Subtle recessed dark hose-clamp strap seat
  addBox(1, 0, LY + 0.098, 0, 0.28, 0.01, D - 0.08, BODY_DARK, 0.15);
  // 4 Countersunk M3 corner screw heads on lid
  [[-px,-pz],[px,-pz],[-px,pz],[px,pz]].forEach(function (p) {
    addCyl(1, p[0], LY + 0.098, p[1], 0.07, 0.014, 14, BODY_DARK, 0.35);
    addCyl(1, p[0], LY + 0.104, p[1], 0.04, 0.01, 10, METAL, 0.75);
  });

  // ---- GROUP 2: Snap-In Teal LED & Button Bezel ----
  var BY = LY + 0.105;
  addChamferBox(2, 0.56, BY, -0.04, 0.56, 0.036, 0.44, 0.012, TEAL, 0.38);
  // 3 Status LED apertures (top row) + 1 central calibration tactile pushbutton
  addCyl(2, 0.41, BY + 0.02, -0.15, 0.048, 0.022, 14, LENS, 0.75);
  addCyl(2, 0.56, BY + 0.02, -0.15, 0.048, 0.022, 14, LENS, 0.75);
  addCyl(2, 0.71, BY + 0.02, -0.15, 0.048, 0.022, 14, LENS, 0.75);
  addCyl(2, 0.56, BY + 0.028, 0.04, 0.082, 0.036, 18, BODY_DARK, 0.35);

  function upload(g) {
    function buf(arr) {
      var b = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, b);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(arr), gl.STATIC_DRAW);
      return b;
    }
    return {
      pos: buf(g.pos), norm: buf(g.norm), col: buf(g.col), spec: buf(g.spec),
      count: g.pos.length / 3
    };
  }
  var meshes = groups.map(upload);

  var aPos = gl.getAttribLocation(prog, "aPos");
  var aNorm = gl.getAttribLocation(prog, "aNorm");
  var aCol = gl.getAttribLocation(prog, "aCol");
  var aSpec = gl.getAttribLocation(prog, "aSpec");
  var uMvp = gl.getUniformLocation(prog, "uMvp");
  var uModel = gl.getUniformLocation(prog, "uModel");
  var uOffset = gl.getUniformLocation(prog, "uOffset");
  var uEye = gl.getUniformLocation(prog, "uEye");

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
  function lookAt(eye, tgt, up) {
    var z = norm3([eye[0]-tgt[0], eye[1]-tgt[1], eye[2]-tgt[2]]);
    var x = norm3([up[1]*z[2]-up[2]*z[1], up[2]*z[0]-up[0]*z[2], up[0]*z[1]-up[1]*z[0]]);
    var y = [z[1]*x[2]-z[2]*x[1], z[2]*x[0]-z[0]*x[2], z[0]*x[1]-z[1]*x[0]];
    return new Float32Array([
      x[0], y[0], z[0], 0,
      x[1], y[1], z[1], 0,
      x[2], y[2], z[2], 0,
      -(x[0]*eye[0]+x[1]*eye[1]+x[2]*eye[2]),
      -(y[0]*eye[0]+y[1]*eye[1]+y[2]*eye[2]),
      -(z[0]*eye[0]+z[1]*eye[1]+z[2]*eye[2]), 1
    ]);
  }
  function rotY(a) {
    var c = Math.cos(a), s = Math.sin(a);
    return new Float32Array([c,0,-s,0, 0,1,0,0, s,0,c,0, 0,0,0,1]);
  }
  function rotX(a) {
    var c = Math.cos(a), s = Math.sin(a);
    return new Float32Array([1,0,0,0, 0,c,s,0, 0,-s,c,0, 0,0,0,1]);
  }

  var yaw = -0.58, pitch = 0.48, targetYaw = yaw, targetPitch = pitch;
  var exploded = false, explodeT = 0, autoSpin = !reduce;
  var dragging = false, lastX = 0, lastY = 0, lastTime = performance.now();

  function resize() {
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var w = Math.max(300, Math.round(canvas.clientWidth * dpr));
    var h = Math.max(220, Math.round(canvas.clientHeight * dpr));
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w; canvas.height = h;
      gl.viewport(0, 0, w, h);
    }
  }

  canvas.addEventListener("pointerdown", function (e) {
    dragging = true; lastX = e.clientX; lastY = e.clientY;
    autoSpin = false; syncSpinBtn();
    if (canvas.setPointerCapture) canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", function (e) {
    if (!dragging) return;
    var dx = e.clientX - lastX, dy = e.clientY - lastY;
    lastX = e.clientX; lastY = e.clientY;
    targetYaw += dx * 0.0085;
    targetPitch = Math.max(-0.35, Math.min(1.22, targetPitch + dy * 0.0075));
  });
  function endDrag() { dragging = false; }
  canvas.addEventListener("pointerup", endDrag);
  canvas.addEventListener("pointercancel", endDrag);

  var btnExp = wrap.querySelector("[data-act='explode']");
  var btnSpin = wrap.querySelector("[data-act='spin']");
  var btnReset = wrap.querySelector("[data-act='reset']");
  function syncSpinBtn() {
    if (!btnSpin) return;
    btnSpin.setAttribute("aria-pressed", String(autoSpin));
    btnSpin.textContent = autoSpin ? "Pause spin" : "Auto-rotate";
  }
  if (btnExp) {
    btnExp.addEventListener("click", function () {
      exploded = !exploded;
      btnExp.setAttribute("aria-pressed", String(exploded));
      btnExp.textContent = exploded ? "Assemble view" : "Explode view";
    });
  }
  if (btnSpin) {
    btnSpin.addEventListener("click", function () { autoSpin = !autoSpin; syncSpinBtn(); });
    syncSpinBtn();
  }
  if (btnReset) {
    btnReset.addEventListener("click", function () {
      targetYaw = -0.58; targetPitch = 0.48; exploded = false;
      if (btnExp) { btnExp.setAttribute("aria-pressed", "false"); btnExp.textContent = "Explode view"; }
    });
  }

  gl.enable(gl.DEPTH_TEST);
  gl.enable(gl.CULL_FACE);

  function bindAttr(buf, loc, size) {
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
  }

  var visible = true;
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(function (es) { visible = es[0].isIntersecting; }, { threshold: 0 }).observe(wrap);
  }

  function frame(now) {
    var dt = Math.min(0.05, (now - lastTime) / 1000);
    lastTime = now;
    if (visible) {
      resize();
      if (autoSpin && !dragging) targetYaw += dt * 0.34;
      yaw += (targetYaw - yaw) * Math.min(1, dt * 9);
      pitch += (targetPitch - pitch) * Math.min(1, dt * 9);
      var goal = exploded ? 1 : 0;
      explodeT += (goal - explodeT) * Math.min(1, dt * (reduce ? 60 : 6.5));

      var eye = [0, 0.55 + explodeT * 0.25, 4.35 + explodeT * 0.45];
      var proj = persp(0.62, canvas.width / canvas.height, 0.1, 30);
      var view = lookAt(eye, [0, explodeT * 0.22, 0], [0, 1, 0]);
      var model = mul(rotX(pitch), rotY(yaw));
      var mvp = mul(mul(proj, view), model);

      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.uniformMatrix4fv(uMvp, false, mvp);
      gl.uniformMatrix4fv(uModel, false, model);
      gl.uniform3fv(uEye, new Float32Array(eye));

      var offsets = [
        [0, 0, 0],
        [0, explodeT * 0.58, 0],
        [0, explodeT * 0.96, 0]
      ];
      for (var i = 0; i < meshes.length; i++) {
        var m = meshes[i];
        gl.uniform3fv(uOffset, new Float32Array(offsets[i]));
        bindAttr(m.pos, aPos, 3);
        bindAttr(m.norm, aNorm, 3);
        bindAttr(m.col, aCol, 3);
        bindAttr(m.spec, aSpec, 1);
        gl.drawArrays(gl.TRIANGLES, 0, m.count);
      }
    }
    requestAnimationFrame(frame);
  }
  resize();
  requestAnimationFrame(frame);
})();
