/* The reflection is a perspective height field, drawn only behind the enclosure.
   The still is a frame of this same scene, including on WebGL-free browsers. */
(() => {
  'use strict';
  const scene = document.querySelector('.product');
  const canvas = scene?.querySelector('.water canvas');
  if (!canvas) return;
  const hero = scene.closest('.hero');
  const rig = scene.querySelector('.turntable');
  const finePointer = matchMedia('(hover: hover) and (pointer:fine)');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const toggle = hero.querySelector('.motion');
  const vertex = `
    attribute vec2 a;
    varying vec2 uv;
    void main() {
      uv = a * vec2(1.2, -.45) + vec2(0., .055);
      gl_Position = vec4(a, 0., 1.);
    }`;
  const fragment = `
    precision highp float;
    varying vec2 uv;
    uniform float time;
    uniform sampler2D grain;
    uniform vec2 center;
    uniform float since;
    vec2 textureField(vec2 p) {
      return texture2D(grain, p / 256.).rg - .5;
    }
    float sq(float v) { return v*v; }
    float lamp(vec3 ray, vec3 lampPos, float width, float sharpness) {
      vec3 d = ray - normalize(lampPos);
      return 1. / (1. + dot(d,d)*width) * exp(-dot(d,d)*sharpness);
    }
    void main() {
      vec2 p = vec2(uv.x, uv.y * 5.5) / max(.26, 1.+uv.y*1.11);
      vec2 drift = vec2(.25,.15) * time;
      vec2 swells = textureField(p * 5.3 + drift);
      vec2 wave = textureField(p * 15. - drift * 1.8 + swells*.4);
      vec2 fine = textureField(p*vec2(64.,90.) + drift * 2. + wave*.5);
      vec2 micro = textureField(p*250. - drift * 1.5 + swells);
      float r = length(p);
      vec2 dir = p / max(.0001,r);
      float radius = r + .032 * swells.x + .010 * wave.y + .003*fine.x;
      float crest = radius*34. - time*1.85 - .5*sin(radius * 13. - time*.54);
      float rings = sin(crest) + .33*sin(crest*2.+1.5)
                     + .38*sin(radius*53. - time*1.12 + .3) + .18*sin(radius*89.-time*2.5);
      float energy = smoothstep(.025,.37,r) * exp(-max(0.,r-.45)*2.6);
      vec2 slope = dir * rings * .128 * energy;
      float impulseR = length(p-center);
      float edge = (impulseR - .38*since);
      slope += .1 * sin(74.*edge) * exp(-95.*sq(edge)-since*1.05)
        * (p-center)/max(.005,impulseR);
      slope += (.055*swells + .022*wave + .022*fine + .016*micro) * (1. + energy*.45);
      vec3 n = normalize(vec3(-slope.x, 1., -slope.y));
      vec3 view = normalize(vec3(-p.x,.61,2.75-p.y));
      vec3 refl = reflect(-view,n);
      float y = refl.y;
      float left = lamp(refl,vec3(-.26,.37,-1.),90.,2.);
      float right = lamp(refl,vec3(.36,.40,-1.),128.,2.);
      float rim = lamp(refl,vec3(.0,.52,-1.),45.,1.);
      float shine = smoothstep(-.12,.1,y) * (.12 + exp(-sq((y-.43)*6.))*1.5
          + .65*exp(-sq((y-.315)*45.)) + exp(-sq((y-.64)*25.)));
      float dark = smoothstep(.16,.72,r);
      float spec = (.15*shine + left*1.15 + right*1.2 + rim*.6) * (.08+.92*dark);
      vec3 light = vec3(.008,.16,.38) * spec;
      light += vec3(.16,.93,1.18) * pow(max(spec-.32,0.),2.2);
      light += vec3(.008,.074,.11) * (swells.x+.64) * (.27 + dark);
      light += vec3(.018,.29,.59) * exp(-sq((r-.51)*4.6)) * (.75+.42*wave.x);
      light += vec3(.005,.48,.64) * exp(-sq((radius-.443)*110.))*smoothstep(-.6,.55,swells.y);
      light += vec3(.75,1.,1.16) * (exp(-sq((y-.590)*78.)) +
        .5*exp(-sq((y-.66)*55.))) * (left+right+.35) * dark;
      light *= (1. - smoothstep(.68, 1.69, r)) * smoothstep(-.3,-.12,uv.y);
      vec3 c = 1. - exp(-light);
      gl_FragColor = vec4(c,1.);
    }`;

  let gl, tick, clock, touch, pulse;
  let visible = false;
  let paused = reduced.matches || !!navigator.connection?.saveData;
  let time = 0;
  let last = 0;
  let impulse = -20;
  let impact = [0,0];
  let aimX = 0, aimY = 0, x = 0, y = 0;
  hero.addEventListener('pointermove', e => {
    if (!finePointer.matches || paused || e.pointerType === 'touch') return;
    const rect = scene.getBoundingClientRect();
    const unit = (v, size) => Math.max(-1, Math.min(1, (v / size - .5) * 1.8));
    aimX = unit(e.clientX - rect.left,rect.width);
    aimY = unit(e.clientY - rect.top,rect.height);
  }, { passive: true });
  hero.addEventListener('pointerleave', () => { aimX = aimY = 0; });
  function tilt(elapsed) {
    if (!rig || Math.abs(aimX-x) + Math.abs(aimY-y) < .001) return;
    const ease = 1 - Math.exp(-elapsed * 7.2);
    x += (aimX-x)*ease;
    y += (aimY-y)*ease;
    rig.style.transform = 'perspective(1200px) rotateX('+(-4*y)+'deg) rotateY('+(5*x)+'deg)';
  }
  function setup() {
    gl = canvas.getContext('webgl', {alpha: false, antialias: false, depth: false, powerPreference: 'low-power'});
    if (!gl) return false;
    const program = gl.createProgram();
    for (const [type, source] of [[gl.VERTEX_SHADER,vertex], [gl.FRAGMENT_SHADER,fragment]]) {
      const part = gl.createShader(type);
      gl.shaderSource(part, source);
      gl.compileShader(part);
      if (!gl.getShaderParameter(part,gl.COMPILE_STATUS)) return false;
      gl.attachShader(program,part);
      gl.deleteShader(part);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return false;
    gl.useProgram(program);
    const pos = gl.getAttribLocation(program, 'a');
    gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
    gl.enableVertexAttribArray(pos);
    gl.vertexAttribPointer(pos,2,gl.FLOAT,false,0,0);
    clock = gl.getUniformLocation(program,'time');
    touch = gl.getUniformLocation(program,'center');
    pulse = gl.getUniformLocation(program,'since');
    // Repeatable two-channel noise. Linear filtering smooths each ripple.
    const noise = new Uint8Array(256*256*4);
    let seed = 39;
    for (let i=0; i<noise.length; i++) {
      seed = Math.imul(seed,1664525) + 1013904223 | 0;
      noise[i] = seed >>> 24;
    }
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,256,256,0,gl.RGBA,gl.UNSIGNED_BYTE,noise);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
    return true;
  }
  function resize() {
    const w = canvas.clientWidth;
    if (!w || !gl) return;
    const width = Math.min(1920, Math.round(w * Math.min(devicePixelRatio,1.5)));
    if (canvas.width === width && canvas.height === Math.round(width*.375)) return;
    canvas.width = width;
    canvas.height = Math.round(width * .375);
    gl.viewport(0,0,canvas.width,canvas.height);
    draw();
  }
  function draw() {
    gl.uniform1f(clock,time);
    gl.uniform2fv(touch,impact);
    gl.uniform1f(pulse,time-impulse);
    gl.drawArrays(gl.TRIANGLES,0,3);
  }
  function frame(now) {
    tick = requestAnimationFrame(frame);
    if (now-last < 32) return;
    tilt(Math.min(.06,(now-last)/1000));
    time += Math.min((now-last)/1000,.07);
    last = now;
    draw();
  }
  function sync() {
    const moving = visible && !document.hidden && !paused && !document.querySelector('dialog[open]');
    hero.classList.toggle('still', !moving);
    toggle.setAttribute('aria-label',paused ? 'Play motion' : 'Pause motion');
    toggle.setAttribute('title',toggle.getAttribute('aria-label'));
    toggle.classList.toggle('paused',paused);
    if (!moving || !gl) {
      cancelAnimationFrame(tick);
      tick = 0;
      return;
    }
    if (!tick) {
      last = performance.now();
      tick = requestAnimationFrame(frame);
    }
  }
  function activate() {
    if (paused || !visible || gl || canvas.dataset.off) return;
    if (!setup()) {
      gl = null;
      canvas.dataset.off = 'true';
      return;
    }
    resize();
    draw();
    canvas.classList.add('ready');
  }
  function setPaused(value) {
    paused = value;
    if (paused && rig) {
      aimX = aimY = x = y = 0;
      rig.style.transform = '';
    }
    activate();
    sync();
  }
  toggle.addEventListener('click', () => setPaused(!paused));
  reduced.addEventListener('change', () => setPaused(reduced.matches));
  scene.addEventListener('pointerdown', e => {
    if (!gl || paused || !e.isPrimary) return;
    const box = canvas.getBoundingClientRect();
    impulse = time;
    impact = [((e.clientX-box.left)/box.width - .5)*2.4, .14];
  },{passive:true});
  canvas.addEventListener('webglcontextlost', e => {
    e.preventDefault();
    canvas.classList.remove('ready');
    gl = null;
    sync();
  });
  canvas.addEventListener('webglcontextrestored', () => { activate(); sync(); });
  if ('ResizeObserver' in window) new ResizeObserver(resize).observe(canvas);
  else window.addEventListener('resize',resize,{passive:true});
  document.addEventListener('visibilitychange',sync);
  const film = document.querySelector('.film-dialog');
  if (film) new MutationObserver(sync).observe(film,{attributes:true,attributeFilter:['open']});
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      activate();
      sync();
    }).observe(hero);
  } else {
    visible = true;
    activate();
  }
  sync();
})();
