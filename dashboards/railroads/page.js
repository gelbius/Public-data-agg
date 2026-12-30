/* Dashboard 05: the railroad map. Three stacked canvases: ground (states), rails (WebGL light), labels.
   Gestures: sideways = time, up/down = zoom, two fingers = pinch and move. With a mouse: wheel = zoom,
   drag = move the map once zoomed in (or time when the whole country is showing). */
(() => {
  "use strict";
  const D = JSON.parse(document.getElementById("data").textContent), M = D.map;
  const $ = (id) => document.getElementById(id);
  const stage = $("stage"), gl0 = $("rails"), gc = $("ground").getContext("2d"), lc = $("labels").getContext("2d");
  const timeEl = $("time"), tcv = timeEl.firstElementChild, tc = tcv.getContext("2d");
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a, b, t) => a + (b - a) * t;
  const ease = (t) => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  const fmt = (n) => n.toLocaleString("en-US");
  const BG = "#07090d", CYAN = "#74e3ff", EMBER = "#ff7a50", DIM = "#9aa2b6";
  const ERA = [[1827, [.60, 1, .93]], [1850, [.26, .90, 1]], [1869, [.20, .58, 1]], [1885, [.36, .36, 1]], [1898, [.66, .32, 1]], [1912, [1, .34, .80]]];
  const [PEAK_T, PEAK] = D.peak;

  // ---------- miles at any moment
  const S = D.series, last = S[S.length - 1];
  function milesAt(t) {
    if (t <= S[0][0]) return S[0][1];
    if (t >= last[0]) return mix(last[1], D.today_miles, clamp((t - last[0]) / (D.end - last[0])));
    let lo = 0, hi = S.length - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (S[m][0] <= t) lo = m; else hi = m; }
    return mix(S[lo][1], S[hi][1], (t - S[lo][0]) / (S[hi][0] - S[lo][0]));
  }
  const lostAt = (t) => t <= PEAK_T ? 0 : clamp((PEAK - milesAt(t)) / (PEAK - D.today_miles));

  // ---------- state. cam: centre in metres (EPSG:5070), s = metres per CSS pixel
  let W = 0, H = 0, dpr = 1, focus = { x: 0, y: 0, w: 0, h: 0 }, fitS = 12000;
  const US = { x: -50000, y: 1590000, w: 4720000, h: 2990000 }, MIN_S = 110;
  const cam = { x: US.x, y: US.y, s: 12000 };
  let year = D.start, speed = 0, playing = false, flight = null, run = null, fling = 0;
  let B = null, R = null, GL = null, sel = null, dirty = true, touched = false, quality = 1;
  const sx = (x) => focus.x + (x - cam.x) / cam.s, sy = (y) => focus.y - (y - cam.y) / cam.s;
  const zoomed = () => cam.s < fitS * .93;

  // ---------- layout: the clear part of the screen the map should sit in
  function layout() {
    W = innerWidth; H = innerHeight; dpr = Math.min(devicePixelRatio || 1, 2.5);
    const wasFit = !zoomed() || !fitS;
    const foot = $("foot").getBoundingClientRect(), head = $("head").getBoundingClientRect();
    let l = 10, r = W - 10, t = head.bottom + 4, b = foot.top - 128;
    if (W >= 900 && H >= 560) { l = 410; r = W - 40; t = 60; b = foot.top - 16; }
    else if (H < 560) { l = 240; t = 40; b = foot.top; }
    focus = { x: (l + r) / 2, y: (t + b) / 2, w: r - l, h: Math.max(120, b - t) };
    fitS = Math.max(US.w / focus.w, US.h / focus.h);
    for (const c of [$("ground"), $("labels")]) { c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); }
    const tr = tcv.getBoundingClientRect(); tcv.width = Math.round(tr.width * dpr); tcv.height = Math.round(tr.height * dpr);
    const g = "7,9,13";
    $("scrim").style.background = W >= 900 && H >= 560
      ? `linear-gradient(90deg, rgba(${g},.94), rgba(${g},.74) 300px, rgba(${g},0) 430px), linear-gradient(0deg, rgba(${g},.96) ${H - foot.top}px, rgba(${g},0) ${H - foot.top + 70}px)`
      : H < 560 ? `linear-gradient(90deg, rgba(${g},.92), rgba(${g},0) 290px), linear-gradient(0deg, rgba(${g},.96) ${H - foot.top}px, rgba(${g},0) ${H - foot.top + 40}px)`
      : `linear-gradient(180deg, rgba(${g},.96) ${head.bottom - 50}px, rgba(${g},0) ${head.bottom + 26}px), linear-gradient(0deg, rgba(${g},.96) ${H - foot.top + 80}px, rgba(${g},0) ${H - foot.top + 170}px)`;
    if (wasFit) { cam.x = US.x; cam.y = US.y; cam.s = fitS; }
    hud = null; if (GL) { GL.size(); lightKey = ""; }
    bound(); wake();
  }
  function bound() {
    cam.s = clamp(cam.s, MIN_S, fitS);
    const mx = Math.max(0, US.w / 2 - focus.w * cam.s * .35), my = Math.max(0, US.h / 2 - focus.h * cam.s * .35), k = clamp((fitS - cam.s) / (fitS * .12));
    cam.x = clamp(cam.x, US.x - mx * k, US.x + mx * k); cam.y = clamp(cam.y, US.y - my * k, US.y + my * k);
  }
  function zoomAt(px, py, f) { // keep the ground under (px, py) still
    const gx = cam.x + (px - focus.x) * cam.s, gy = cam.y - (py - focus.y) * cam.s;
    cam.s = clamp(cam.s * f, MIN_S, fitS);
    cam.x = gx - (px - focus.x) * cam.s; cam.y = gy + (py - focus.y) * cam.s;
    bound(); wake();
  }

  // ---------- data
  async function load() {
    const gz = async (r) => { // some servers already unzip for us; check the first two bytes
      const b = new Uint8Array(await r.arrayBuffer());
      if (b[0] !== 0x1f || b[1] !== 0x8b) return b;
      return new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
    };
    const ok = (r) => { if (!r.ok) throw Error(r.url + " " + r.status); return r; };
    const [raw, base] = await Promise.all([fetch("rails.bin").then(ok).then(gz), fetch("base.json").then(ok).then((r) => r.json())]);
    const nl = M.lines, nv = M.verts; let o = 0;
    const u16 = (n) => { const a = new Uint16Array(n); let v = 0; for (let i = 0; i < n; i++) { v = (v + raw[o + i] + (raw[o + n + i] << 8)) & 65535; a[i] = v; } o += 2 * n; return a; };
    const cnt = u16(nl), name = u16(nl), win = u16(nl), qx = u16(nv), qy = u16(nv), qt = u16(nv), fl = raw.subarray(o, o + nv);
    const start = new Uint32Array(nl + 1); for (let i = 0; i < nl; i++) start[i + 1] = start[i] + cnt[i];
    const X = new Float32Array(nv), Y = new Float32Array(nv), T = new Float32Array(nv);
    for (let i = 0; i < nv; i++) { X[i] = qx[i] * M.q + M.x0; Y[i] = qy[i] * M.q + M.y0; T[i] = qt[i] / M.tq + M.t0; }
    R = { nl, nv, cnt, name, win, X, Y, T, fl, start };
    for (const k of ["states", "land", "lakes"]) base[k] = base[k].map((a) => Float32Array.from(a, (v) => v * 1000));
    base.spots = [...base.cities.map((c) => [c[0], c[1] * 1000, c[2] * 1000, c[3], c[4], 0]), ...base.places.map((c, i) => [c[0], c[1] * 1000, c[2] * 1000, c[3], "r", i + 1])];
    B = base;
  }

  // segments sorted by build time, so "everything up to 1869" is just the first n of a tile
  function segments(tol) {
    const { nl, start, X, Y, T, fl } = R, keep = new Uint8Array(R.nv), out = [];
    const stack = [];
    for (let l = 0; l < nl; l++) {
      const a = start[l], b = start[l + 1] - 1; keep[a] = keep[b] = 1;
      if (!tol) { keep.fill(1, a, b); continue; }
      stack.push(a, b);
      while (stack.length) {
        const j = stack.pop(), i = stack.pop(); if (j - i < 2) continue;
        const dx = X[j] - X[i], dy = Y[j] - Y[i], L = Math.hypot(dx, dy) || 1; let m = 0, w = 0;
        for (let k = i + 1; k < j; k++) {
          let d = Math.abs((X[k] - X[i]) * dy - (Y[k] - Y[i]) * dx) / L;
          if (fl[k] !== fl[i] && fl[k] !== fl[j]) d = 1e9;                       // keep changes of status
          if (d > m) { m = d; w = k; }
        }
        if (m > tol || (j - i) > 24) { if (!w) w = (i + j) >> 1; keep[w] = 1; stack.push(i, w, w, j); }
      }
    }
    for (let l = 0; l < nl; l++) { let p = start[l]; for (let k = p + 1; k < start[l + 1]; k++) if (keep[k]) { out.push(p, k); p = k; } }
    return out;
  }
  const TX = 9, TY = 6, tileOf = (x, y) => clamp(Math.floor((x - (US.x - US.w / 2)) / US.w * TX), 0, TX - 1) + TX * clamp(Math.floor((y - (US.y - US.h / 2)) / US.h * TY), 0, TY - 1);
  function pack(pairs, tiled) {
    const { X, Y, T, fl } = R, n = pairs.length / 2, t0 = new Float32Array(n), tile = new Uint8Array(n), ord = new Uint32Array(n);
    for (let i = 0; i < n; i++) { const a = pairs[2 * i], b = pairs[2 * i + 1]; t0[i] = Math.min(T[a], T[b]); tile[i] = tiled ? tileOf((X[a] + X[b]) / 2, (Y[a] + Y[b]) / 2) : 0; ord[i] = i; }
    ord.sort((a, b) => tile[a] - tile[b] || t0[a] - t0[b]);
    const buf = new Float32Array(n * 8), times = new Float32Array(n), tiles = [];
    for (let i = 0; i < n; i++) {
      const k = ord[i], a = pairs[2 * k], b = pairs[2 * k + 1];
      buf.set([X[a], Y[a], X[b], Y[b], T[a], T[b], fl[a], fl[b]], i * 8); times[i] = t0[k];
      const c = tiles[tiles.length - 1]; if (!c || c.id !== tile[k]) tiles.push({ id: tile[k], a: i, b: i + 1 }); else c.b = i + 1;
    }
    return { buf, times, tiles };
  }

  // ---------- the light: lines add up, then bloom
  function makeGL(near, far) {
    const gl = gl0.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false });
    if (!gl) return null;
    const float = gl.getExtension("EXT_color_buffer_float") || gl.getExtension("EXT_color_buffer_half_float");
    const prog = (v, f) => {
      const p = gl.createProgram();
      for (const [t, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) {
        const o = gl.createShader(t); gl.shaderSource(o, "#version 300 es\nprecision highp float;\n" + s); gl.compileShader(o);
        if (!gl.getShaderParameter(o, gl.COMPILE_STATUS) && !gl.isContextLost()) throw Error(gl.getShaderInfoLog(o));
        gl.attachShader(p, o);
      }
      gl.linkProgram(p); const u = {};
      for (let i = 0, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS) || 0; i < n; i++) { const a = gl.getActiveUniform(p, i).name.replace("[0]", ""); u[a] = gl.getUniformLocation(p, a); }
      return { p, u };
    };
    const quad = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, quad); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, -1, 1, -1, 0, 1, 1, 1]), gl.STATIC_DRAW);
    const mesh = (m) => {
      const vao = gl.createVertexArray(), b = gl.createBuffer(); gl.bindVertexArray(vao);
      gl.bindBuffer(gl.ARRAY_BUFFER, quad); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, m.buf, gl.STATIC_DRAW);
      for (const l of [1, 2, 3]) { gl.enableVertexAttribArray(l); gl.vertexAttribDivisor(l, 1); }
      return { ...m, vao, b };
    };
    const N = mesh(near), F = mesh(far);
    const line = prog(`layout(location=0)in vec2 q;layout(location=1)in vec4 s;layout(location=2)in vec2 t;layout(location=3)in vec2 a;
      uniform vec3 cam;uniform vec2 sc,mid;uniform float hw;out float vt,va,vd;flat out float nw;
      void main(){vec2 A=mid+(s.xy-cam.xy)/cam.z,C=mid+(s.zw-cam.xy)/cam.z,d=C-A;float L=length(d);d=L>1e-4?d/L:vec2(1,0);vec2 n=vec2(-d.y,d.x);float e=hw+1.;
      vec2 p=mix(A,C,q.x)+d*(q.x*2.-1.)*.25+n*q.y*e;vd=q.y*e;vt=mix(t.x,t.y,q.x);va=mix(a.x,a.y,q.x);nw=a.x>1.5?1.:0.;gl_Position=vec4(p/sc*2.-1.,0,1);}`,
      `in float vt,va,vd;flat in float nw;out vec4 o;uniform float hw,now,tau,lost,gain;uniform vec3 ec[6];uniform float ey[6];
      vec3 era(float y){vec3 c=ec[0];for(int i=0;i<5;i++)c=mix(c,ec[i+1],clamp((y-ey[i])/(ey[i+1]-ey[i]),0.,1.));return c;}
      void main(){float cov=clamp(hw+.5-abs(vd),0.,1.);if(cov<=0.)discard;
      if(nw>.5){o=vec4(vec3(.36,.86,1.)*.85*cov*lost*gain,1);return;}
      if(vt>now)discard;vec3 col=era(vt)*.62;float act=smoothstep(.35,.65,va);
      vec3 fin=mix(vec3(1.,.27,.10)*.44,vec3(.36,.86,1.)*.8,act);col=mix(col,fin,lost);
      float hot=exp(-(now-vt)/tau)*(1.-lost);col+=vec3(1.,.93,.78)*(1.9*hot*hot+.9*hot);o=vec4(col*cov*gain,1);}`);
    const full = "layout(location=0)in vec2 q;out vec2 v;void main(){v=vec2(q.x,q.y*.5+.5);gl_Position=vec4(q.x*2.-1.,q.y,0,1);}";
    const blur = prog(full, `in vec2 v;out vec4 o;uniform sampler2D s;uniform vec2 d;void main(){vec3 c=vec3(0);float w=0.;for(int i=-5;i<=5;i++){float k=exp(-float(i*i)/9.);c+=texture(s,v+d*float(i)).rgb*k;w+=k;}o=vec4(c/w,1);}`);
    const comp = prog(full, `in vec2 v;out vec4 o;uniform sampler2D s,b1,b2;uniform float gain;void main(){vec3 c=(texture(s,v).rgb+texture(b1,v).rgb*.44+texture(b2,v).rgb*.6)/gain;
      float L=max(c.r,max(c.g,c.b));vec3 h=c/max(L,1e-4);float k=1.-exp(-1.25*L),wh=smoothstep(1.6,5.5,L)*.75;o=vec4(mix(h,vec3(1),wh)*k,k);}`);
    let hdr = !!float, T = null, w = 0, h = 0;
    const target = (tw, th) => {
      const t = gl.createTexture(), f = gl.createFramebuffer(); tw = Math.max(2, tw | 0); th = Math.max(2, th | 0);
      gl.bindTexture(gl.TEXTURE_2D, t);
      if (hdr) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, tw, th, 0, gl.RGBA, gl.HALF_FLOAT, null); else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, tw, th, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
      gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
      return { t, f, w: tw, h: th, ok: gl.checkFramebufferStatus(gl.FRAMEBUFFER) === gl.FRAMEBUFFER_COMPLETE };
    };
    function size(q = sharp ? 1 : quality) {
      const k = dpr * q; w = Math.round(W * k); h = Math.round(H * k); gl0.width = w; gl0.height = h;
      if (T) for (const x of T) { gl.deleteTexture(x.t); gl.deleteFramebuffer(x.f); }
      const make = () => [target(w, h), target(w / 2, h / 2), target(w / 2, h / 2), target(w / 6, h / 6), target(w / 6, h / 6)];
      T = make(); if (hdr && !T[0].ok) { hdr = false; T = make(); }
    }
    function draw(now, tau, lost) {
      const k = w / W, m = cam.s / k, mesh = m > 2300 ? F : N, gain = hdr ? 1 : .3; // m = metres per real pixel
      gl.bindFramebuffer(gl.FRAMEBUFFER, T[0].f); gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT);
      gl.useProgram(line.p); const u = line.u;
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
      gl.uniform3f(u.cam, cam.x, cam.y, m); gl.uniform2f(u.sc, w, h); gl.uniform2f(u.mid, focus.x * k, h - focus.y * k);
      gl.uniform1f(u.hw, m > 1250 ? mix(.95, .42, clamp((m - 1250) / 2200)) : mix(1.7, .95, clamp((m - 150) / 1100)));
      gl.uniform1f(u.now, now); gl.uniform1f(u.tau, tau); gl.uniform1f(u.lost, lost); gl.uniform1f(u.gain, gain);
      gl.uniform3fv(u.ec, ERA.flatMap((e) => e[1])); gl.uniform1fv(u.ey, ERA.map((e) => e[0]));
      gl.bindVertexArray(mesh.vao); gl.bindBuffer(gl.ARRAY_BUFFER, mesh.b);
      const x0 = cam.x - focus.x * cam.s, x1 = cam.x + (W - focus.x) * cam.s, y1 = cam.y + focus.y * cam.s, y0 = cam.y - (H - focus.y) * cam.s, pad = 3000, tw = US.w / TX, th = US.h / TY;
      for (const t of mesh.tiles) {
        if (mesh === N) { // skip tiles that are off screen (edge tiles also hold anything beyond them)
          const i = t.id % TX, j = (t.id / TX) | 0, l = US.x - US.w / 2 + i * tw, b = US.y - US.h / 2 + j * th;
          if ((i < TX - 1 && l + tw + pad < x0) || (i && l - pad > x1) || (j < TY - 1 && b + th + pad < y0) || (j && b - pad > y1)) continue;
        }
        let lo = t.a, hi = t.b; while (lo < hi) { const c = (lo + hi) >> 1; if (mesh.times[c] <= now) lo = c + 1; else hi = c; }
        const n = lo - t.a, o = t.a * 32; if (!n) continue;
        gl.vertexAttribPointer(1, 4, gl.FLOAT, false, 32, o); gl.vertexAttribPointer(2, 2, gl.FLOAT, false, 32, o + 16); gl.vertexAttribPointer(3, 2, gl.FLOAT, false, 32, o + 24);
        gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, n);
      }
      gl.disable(gl.BLEND);
      const [A, a1, a2, b1, b2] = T, z = k / 2; // z keeps the glow the same size on every screen
      const pass = (src, dst, dx, dy) => { gl.bindFramebuffer(gl.FRAMEBUFFER, dst.f); gl.viewport(0, 0, dst.w, dst.h); gl.useProgram(blur.p); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, src.t); gl.uniform1i(blur.u.s, 0); gl.uniform2f(blur.u.d, dx * z / w, dy * z / h); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); };
      pass(A, a1, 1.5, 0); pass(a1, a2, 0, 1.5); pass(a2, b1, 5, 0); pass(b1, b2, 0, 9); pass(b2, b1, 9, 0); pass(b1, b2, 0, 9);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, w, h); gl.useProgram(comp.p);
      [[A, "s"], [a2, "b1"], [b2, "b2"]].forEach(([t, k2], i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t.t); gl.uniform1i(comp.u[k2], i); });
      gl.uniform1f(comp.u.gain, gain); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
    size();
    return { draw, size, gl };
  }

  // ---------- ground and labels
  function poly(c, shapes) {
    c.beginPath();
    for (const a of shapes) { for (let i = 0; i < a.length; i += 2) { const x = sx(a[i]), y = sy(a[i + 1]); if (i) c.lineTo(x, y); else c.moveTo(x, y); } c.closePath(); }
  }
  let groundKey = "";
  function drawGround() {
    const key = [cam.x, cam.y, cam.s, W, H].join(); if (key === groundKey) return; groundKey = key;
    const c = gc; c.setTransform(dpr, 0, 0, dpr, 0, 0); c.fillStyle = BG; c.fillRect(0, 0, W, H); c.lineJoin = "round";
    poly(c, B.land); c.fillStyle = "rgba(120,145,190,.045)"; c.fill();
    poly(c, B.states); c.fillStyle = "rgba(132,160,214,.10)"; c.fill("evenodd"); c.strokeStyle = "rgba(170,195,240,.22)"; c.lineWidth = zoomed() ? 1 : .6; c.stroke();
    poly(c, B.lakes); c.fillStyle = "rgba(20,44,66,.75)"; c.fill("evenodd");
  }
  let hud = null;
  function hudBoxes() { // the words on screen: labels keep out of their way
    if (!hud) hud = [".bar > a", ".bar > button", "h1", "#year", "#miles", "#cap:not(.off)", "#foot"].flatMap((q) => [...document.querySelectorAll(q)]).map((e) => {
      const g = document.createRange(); g.selectNodeContents(e); const b = (e.id === "foot" ? e : g).getBoundingClientRect(); return [b.left - 8, b.top - 4, b.right + 8, e.id === "foot" ? H + 50 : b.bottom + 4]; });
    return hud.slice();
  }
  function drawLabels(now, pulse) {
    const c = lc; c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, H); c.lineJoin = "round";
    if (sel) { // the tapped line, in white
      const { start, X, Y } = R; c.beginPath();
      for (let i = start[sel.l]; i < start[sel.l + 1]; i++) { const x = sx(X[i]), y = sy(Y[i]); if (i === start[sel.l]) c.moveTo(x, y); else c.lineTo(x, y); }
      c.lineCap = "round"; c.strokeStyle = "rgba(7,9,13,.8)"; c.lineWidth = 7; c.stroke(); c.strokeStyle = "#fff"; c.lineWidth = 3; c.stroke();
    }
    const boxes = hudBoxes(), hits = (b) => boxes.some((o) => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1]);
    const budget = fitS / cam.s, small = W < 700, max = budget < 1.25 ? 0 : budget < 2.4 ? 25 : budget < 5 ? 110 : 999;
    c.font = `600 ${small ? 12 : 13}px Manrope, system-ui, sans-serif`;
    for (const [n, x, y, t, al, rank] of B.spots) {
      if (rank > max) break; if (t > now) continue;
      const X = sx(x), Y = sy(y); if (X < 4 || X > W - 4 || Y < 0 || Y > H) continue;
      const w = c.measureText(n).width, sides = al === "l" ? ["l", "r"] : al === "b" ? ["b", "r", "l"] : ["r", "l"]; let put = null;
      for (const s of sides) {
        const L = s === "r" ? X + 8 : s === "l" ? X - 8 - w : X - w / 2, T = s === "b" ? Y + 7 : Y - 8, b = [L - 4, T - 2, L + w + 4, T + 17];
        if (L < 4 || L + w > W - 4 || hits(b)) continue; put = [L, T, b]; break;
      }
      if (!put || hits([X - 4, Y - 4, X + 4, Y + 4])) continue;
      boxes.push(put[2], [X - 5, Y - 5, X + 5, Y + 5]); c.globalAlpha = clamp((now - t) / .8 + .15);
      c.fillStyle = BG; c.beginPath(); c.arc(X, Y, 4, 0, 7); c.fill(); c.fillStyle = "#f5f7fc"; c.beginPath(); c.arc(X, Y, 2.4, 0, 7); c.fill();
      c.lineWidth = 4; c.strokeStyle = "rgba(7,9,13,.85)"; c.strokeText(n, put[0], put[1] + 12); c.fillText(n, put[0], put[1] + 12);
    }
    c.globalAlpha = 1;
    if (moment) for (const k of moment.pins || []) {
      const X = sx(B.pins[k][0] * 1000), Y = sy(B.pins[k][1] * 1000); c.strokeStyle = CYAN; c.lineWidth = 1.6; c.beginPath(); c.arc(X, Y, 8, 0, 7); c.stroke();
      if (!calm) { c.globalAlpha = 1 - pulse; c.beginPath(); c.arc(X, Y, 8 + pulse * 24, 0, 7); c.stroke(); c.globalAlpha = 1; }
    }
  }

  // ---------- timeline
  const T0 = Math.floor(D.start), T1 = Math.ceil(D.end), tx = (t, w) => 7 + (t - T0) / (T1 - T0) * (w - 14);
  const css = (a) => `rgb(${a.map((v) => Math.round(v * 255)).join()})`;
  function drawTime() {
    const c = tc, w = tcv.width / dpr, h = tcv.height / dpr, y0 = h - 22, top = 12, yv = (m) => y0 - m / PEAK * (y0 - top);
    c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, w, h);
    const g = c.createLinearGradient(tx(T0, w), 0, tx(T1, w), 0); for (const [y, k] of ERA) g.addColorStop((y - T0) / (T1 - T0), css(k)); g.addColorStop((1917 - T0) / (T1 - T0), css(ERA[5][1])); g.addColorStop((1926 - T0) / (T1 - T0), DIM); g.addColorStop(1, DIM);
    const path = (a, b) => { c.beginPath(); c.moveTo(tx(a, w), yv(milesAt(a))); for (let y = a; y < b; y += .5) c.lineTo(tx(y, w), yv(milesAt(y))); c.lineTo(tx(b, w), yv(milesAt(b))); };
    const strokes = (a, b, alpha, lw) => { c.globalAlpha = alpha; c.strokeStyle = g; c.lineWidth = lw; const m = Math.min(b, last[0]); if (a < m) { path(a, m); c.stroke(); } if (b > last[0]) { path(Math.max(a, last[0]), b); c.setLineDash([3, 4]); c.stroke(); c.setLineDash([]); } c.globalAlpha = 1; };
    path(D.start, year); c.lineTo(tx(year, w), y0); c.lineTo(tx(D.start, w), y0); c.closePath(); c.globalAlpha = .28; c.fillStyle = g; c.fill(); c.globalAlpha = 1;
    strokes(D.start, D.end, .3, 1.5); strokes(D.start, year, 1, 2.5);
    c.fillStyle = "rgba(255,255,255,.2)"; c.fillRect(tx(T0, w), y0, w - 14, 1);
    c.font = `400 12px "IBM Plex Mono", monospace`; c.textAlign = "center"; c.fillStyle = DIM;
    for (const y of [1850, 1900, 1950, 2000]) { c.fillRect(tx(y, w), y0, 1, 6); c.fillText(y, tx(y, w), y0 + 19); }
    c.fillStyle = "#fff"; for (const m of D.moments) { c.globalAlpha = m === moment ? 1 : .55; c.beginPath(); c.arc(tx(m.play[1] > 2000 ? 1945 : m.play[1], w), y0, m === moment ? 3.4 : 2.2, 0, 7); c.fill(); } c.globalAlpha = 1;
    const X = tx(year, w); c.fillStyle = "rgba(255,255,255,.8)"; c.fillRect(X - .5, 2, 1, y0 - 2); c.shadowColor = CYAN; c.shadowBlur = 14; c.fillStyle = "#fff"; c.beginPath(); c.arc(X, yv(milesAt(year)), 6, 0, 7); c.fill(); c.shadowBlur = 0;
  }

  // ---------- words
  let moment = null, shown = {};
  const put = (k, v, f) => { if (shown[k] !== v) { shown[k] = v; f(v); } };
  function words() {
    const y = Math.min(Math.floor(year + 1e-6), Math.floor(D.end)), mi = milesAt(year);
    put("y", y, (v) => { $("year").textContent = v; timeEl.setAttribute("aria-valuenow", v); });
    const mt = fmt(year > last[0] ? Math.round(mi / 1000) * 1000 : Math.round(mi));
    put("m", mt, (v) => { $("miles").firstElementChild.textContent = v; timeEl.setAttribute("aria-valuetext", `${y}, ${v} miles`); });
    moment = D.moments.find((m) => year >= m.show[0] && year <= m.show[1]) || null;
    const say = year >= D.finale.show[0] ? D.finale : moment;
    put("c", say, (v) => { hud = null; const c = $("cap"); c.classList.toggle("off", !v); if (v) { c.children[0].textContent = v.when; c.children[1].textContent = v.title; c.children[2].textContent = v.text; } });
    put("k", year > PEAK_T + 1, (v) => {
      $("key").innerHTML = v ? `<span><i style="--k:${CYAN}"></i>In service today</span><span><i style="--k:${EMBER}"></i>Not in use</span>` : `<span>Built early<i class="ramp"></i>Built late</span>`;
    });
    put("z", [zoomed(), cam.s <= MIN_S * 1.01].join(), () => { $("home").hidden = !zoomed(); $("out").disabled = !zoomed(); $("in").disabled = cam.s <= MIN_S * 1.01; });
    put("p", playing, (v) => { $("play").innerHTML = v ? '<svg viewBox="0 0 24 24"><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/></svg>' : '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>'; $("play").setAttribute("aria-label", v ? "Pause" : "Play"); });
  }

  // ---------- which line is this?
  let grid = null; const CELL = 20000;
  function pick(px, py, reach) {
    if (cam.s > 2600) return null;
    const { X, Y, T, fl, start, nl } = R;
    if (!grid) { // built the first time someone asks
      grid = new Map();
      for (let l = 0; l < nl; l++) for (let i = start[l]; i < start[l + 1] - 1; i++) { const k = Math.floor((X[i] + X[i + 1]) / 2 / CELL) * 1000 + Math.floor((Y[i] + Y[i + 1]) / 2 / CELL); let g = grid.get(k); if (!g) grid.set(k, g = []); g.push(l, i); }
    }
    const gx = cam.x + (px - focus.x) * cam.s, gy = cam.y - (py - focus.y) * cam.s, r = reach * cam.s, cr = Math.ceil((r + 1600) / CELL), cx = Math.floor(gx / CELL), cy = Math.floor(gy / CELL);
    let best = r, hit = null;
    for (let i = cx - cr; i <= cx + cr; i++) for (let j = cy - cr; j <= cy + cr; j++) {
      const g = grid.get(i * 1000 + j); if (!g) continue;
      for (let k = 0; k < g.length; k += 2) {
        const v = g[k + 1]; if (fl[v] === 2 ? year <= PEAK_T : T[v] > year) continue;
        const dx = X[v + 1] - X[v], dy = Y[v + 1] - Y[v], u = clamp(((gx - X[v]) * dx + (gy - Y[v]) * dy) / (dx * dx + dy * dy || 1)), d = Math.hypot(X[v] + u * dx - gx, Y[v] + u * dy - gy);
        if (d < best) { best = d; hit = { l: g[k], v }; }
      }
    }
    return hit;
  }
  function select(hit, px, py) {
    if ((hit && sel && hit.l === sel.l) || (!hit && !sel)) return;
    sel = hit; const tip = $("tip"); tip.hidden = !hit; wake(); if (!hit) return;
    const isNew = R.fl[hit.v] === 2, nm = R.name[hit.l] ? M.names[R.name[hit.l] - 1].replace(/\*$/, "").replace(/ RR$/, " Railroad") : "", w = isNew ? null : M.windows[R.win[hit.l]];
    let built = "Built after 1911";
    if (w) { const a = Math.floor(w[0]), b = Math.max(a, Math.ceil(w[1]) - 1); built = a === b ? `On the map by ${a}` : `Built between ${a} and ${b}`; }
    let on = 0, n = 0; for (let i = R.start[hit.l]; i < R.start[hit.l + 1]; i++, n++) on += R.fl[i] ? 1 : 0;
    const st = on > n * .5; tip.textContent = "";
    const add = (tag, t) => { const e = document.createElement(tag); e.textContent = t; tip.append(e); return e; };
    if (nm) add("b", nm); add(nm ? "span" : "b", built);
    const s = add("span", ""); s.className = "s"; s.innerHTML = `<i style="--k:${st ? CYAN : EMBER}"></i>${st ? "In service today" : "Not in use today"}`;
    const r = tip.getBoundingClientRect(); let x = px + 16, y = py - r.height - 14; if (x + r.width > W - 10) x = px - r.width - 16; if (y < 10) y = py + 20;
    tip.style.transform = `translate(${Math.round(clamp(x, 10, W - r.width - 10))}px,${Math.round(y)}px)`; $("live").textContent = tip.textContent;
  }

  // ---------- motion
  const pace = (y) => y < 1840 ? 4.5 : y < 1917 ? 6.5 : 13; // years per second when playing
  let raf = 0, before = 0, slow = 0, settle = 0, lightKey = "", busy = false;
  function light(tau) { // skip the heavy work when nothing about the light changed (e.g. only a pin is pulsing)
    const k = [year, tau.toFixed(3), cam.x, cam.y, cam.s, W, H, gl0.width].join(); if (k === lightKey) return; lightKey = k; GL.draw(year, tau, lostAt(year));
  }
  function wake() { dirty = true; if (!raf && !busy && GL && B) { before = 0; raf = requestAnimationFrame(frame); } }
  function frame(now) {
    const dt = before ? clamp((now - before) / 1000, .001, .1) : 1 / 60, real = before ? now - before : 0; before = now; raf = 0; dirty = false; busy = true;
    const y0 = year;
    if (flight) {
      flight.t += dt / flight.d; const f = flight, u = ease(clamp(f.t)), s = Math.exp(mix(Math.log(f.a.s), Math.log(f.b.s), u) + f.lift * Math.sin(Math.PI * clamp(f.t)));
      const v = Math.abs(f.a.s - f.b.s) < 1 ? u : (Math.exp(mix(Math.log(f.a.s), Math.log(f.b.s), u)) - f.a.s) / (f.b.s - f.a.s); // pan in step with zoom
      cam.x = mix(f.a.x, f.b.x, v); cam.y = mix(f.a.y, f.b.y, v); cam.s = Math.min(fitS, s); if (f.year != null) year = mix(f.y0, f.year, u);
      if (f.t >= 1) { flight = null; cam.s = f.b.s; cam.x = f.b.x; cam.y = f.b.y; bound(); if (f.then) f.then(); }
    } else if (run) { year += (run.to - run.from) / run.secs * dt; if (year >= Math.min(run.to, D.end)) { year = Math.min(run.to, D.end); run = null; playing = false; } }
    else if (playing) { year += pace(year) * dt; if (year >= D.end) { year = D.end; playing = false; } }
    else if (fling) { year = clamp(year + fling * dt, D.start, D.end); fling *= Math.exp(-dt * 4.5); if (Math.abs(fling) < 1.2 || year === D.start || year === D.end) fling = 0; }
    speed = mix(speed, Math.abs(year - y0) / dt, .25); if (year !== y0) settle = 0; else settle += dt;
    const tau = clamp(speed * .42, .35, 5);
    words(); drawGround(); light(tau); drawLabels(year, (now / 1600) % 1); drawTime();
    // hold a steady frame rate: draw fewer pixels if this device can't keep up, sharpen again at rest
    busy = false;
    const moving = playing || flight || run || fling || drag.on || settle < .7;
    if (real && moving && !document.hidden) { slow = mix(slow, real, .12); if (slow > 40 && quality > .5) { quality = Math.max(.5, quality - .25); slow = 16; GL.size(quality); lightKey = ""; } }
    if (moving && sharp) { sharp = false; if (quality < 1) { GL.size(quality); lightKey = ""; } }
    if (!moving && !sharp) { sharp = true; if (quality < 1) { GL.size(1); lightKey = ""; light(tau); } }
    if (moving || (moment && moment.pins.length && !calm) || dirty) raf = raf || requestAnimationFrame(frame); else if (!raf) save();
  }
  let sharp = false, goal = null;
  function stop() { goal = null; playing = false; run = null; flight = null; fling = 0; }
  function setYear(y) { year = clamp(y, D.start, D.end); if (sel) select(null); wake(); }
  function flyTo(b, y, d, then) {
    if (calm) { Object.assign(cam, b); if (y != null) year = y; bound(); wake(); if (then) then(); return; }
    const far = Math.hypot(b.x - cam.x, b.y - cam.y) / Math.max(b.s, cam.s) / focus.w;
    flight = { t: 0, d, a: { ...cam }, b, y0: year, year: y, lift: clamp(far - .3, 0, 1.6) * .55, then }; wake();
  }
  const home = () => ({ x: US.x, y: US.y, s: fitS });
  function goMoment(m) {
    stop(); select(null); hideHint(); goal = m;
    const v = m.view ? { x: m.view[0] * 1000, y: m.view[1] * 1000, s: clamp(m.view[2] * 1000 / Math.min(focus.w, focus.h * 1.6), MIN_S, fitS) } : home();
    flyTo(v, m.play[0], 1.9, () => { if (calm) { setYear(m.play[1]); return; } run = { from: m.play[0], to: m.play[1], secs: m.secs }; playing = true; wake(); });
    $("live").textContent = `${m.when}. ${m.title}. ${m.text}`;
  }

  // ---------- shareable address: #1869/x/y/zoom
  let saveT = 0;
  function save() { clearTimeout(saveT); saveT = setTimeout(() => { if (touched) history.replaceState(null, "", `#${year.toFixed(1)}` + (zoomed() ? `/${Math.round(cam.x / 1000)}/${Math.round(cam.y / 1000)}/${(fitS / cam.s).toFixed(2)}` : "")); }, 250); }
  function restore() {
    const p = location.hash.slice(1).split("/").map(Number); if (!p[0] || p.some(isNaN)) return false;
    year = clamp(p[0], D.start, D.end); if (p.length === 4) { cam.x = p[1] * 1000; cam.y = p[2] * 1000; cam.s = clamp(fitS / p[3], MIN_S, fitS); bound(); } return true;
  }

  // ---------- fingers, mouse, keys
  const drag = { on: false }, pts = new Map(), YEARS = 95; // one full swipe across a phone = 95 years
  const rate = () => YEARS / Math.min(W, 820);
  function hideHint() { if (!touched) { touched = true; $("hint").classList.add("off"); } }
  const two = () => { const [a, b] = [...pts.values()]; return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, d: Math.hypot(a.x - b.x, a.y - b.y) || 1 }; };
  stage.addEventListener("pointerdown", (e) => {
    if (e.button) return; if (e.isPrimary) pts.clear(); // a first finger means no others are down, even if we missed one lifting
    stage.setPointerCapture(e.pointerId); pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    stop(); hideHint(); drag.on = true;
    if (pts.size === 1) Object.assign(drag, { mode: null, x: e.clientX, y: e.clientY, px: e.clientX, py: e.clientY, v: 0, at: e.timeStamp, t0: e.timeStamp, year0: year, mouse: e.pointerType === "mouse" });
    else if (pts.size === 2) {
      if (drag.mode === "time" && e.timeStamp - drag.t0 < 400) year = drag.year0; // it was a pinch all along: undo the first finger's drift
      drag.mode = "pinch"; drag.p = two(); select(null);
    }
    wake();
  });
  stage.addEventListener("pointermove", (e) => {
    if (!pts.has(e.pointerId)) { if (e.pointerType === "mouse" && !playing && !flight && R) select(pick(e.clientX, e.clientY, 9), e.clientX, e.clientY); return; }
    pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (drag.mode === "pinch") { if (pts.size < 2) return; const p = two(); cam.x -= (p.x - drag.p.x) * cam.s; cam.y += (p.y - drag.p.y) * cam.s; zoomAt(p.x, p.y, drag.p.d / p.d); drag.p = p; return; }
    if (drag.mode === "done") return; // one finger of a pinch has lifted: hold still until the other does too
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!drag.mode) {
      if (Math.hypot(dx, dy) < (drag.mouse ? 4 : 9) || (!drag.mouse && e.timeStamp - drag.t0 < 60)) return; // give a second finger time to land
      drag.mode = drag.mouse ? (zoomed() ? "pan" : "time") : Math.abs(dx) > Math.abs(dy) ? "time" : "zoom"; stage.classList.add("busy"); select(null); drag.px = e.clientX; drag.py = e.clientY; return;
    }
    const mx = e.clientX - drag.px, my = e.clientY - drag.py, dt = Math.max(1, e.timeStamp - drag.at) / 1000; drag.px = e.clientX; drag.py = e.clientY; drag.at = e.timeStamp;
    if (drag.mode === "time") { const y = mx * rate(); drag.v = mix(drag.v, y / dt, .4); setYear(year + y); }
    else if (drag.mode === "zoom") zoomAt(drag.x, drag.y, Math.exp(my * .0095));
    else { cam.x -= mx * cam.s; cam.y += my * cam.s; bound(); wake(); }
  });
  function up(e) {
    if (!pts.delete(e.pointerId)) return;
    if (pts.size) { if (drag.mode === "pinch") drag.mode = "done"; return; }
    drag.on = false; stage.classList.remove("busy");
    if (drag.mode === "time" && e.timeStamp - drag.at < 60 && !calm) fling = clamp(drag.v, -90, 90);
    if (!drag.mode && e.type === "pointerup" && R) {
      const again = e.timeStamp - (drag.tap || 0) < 320 && Math.hypot(e.clientX - drag.tx, e.clientY - drag.ty) < 30; drag.tap = e.timeStamp; drag.tx = e.clientX; drag.ty = e.clientY;
      if (again) { drag.tap = 0; step(.4, e.clientX, e.clientY); } else select(pick(e.clientX, e.clientY, drag.mouse ? 9 : 22), e.clientX, e.clientY);
    }
    wake();
  }
  stage.addEventListener("pointerup", up); stage.addEventListener("pointercancel", up);
  stage.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse" && !drag.on) select(null); });
  stage.addEventListener("wheel", (e) => {
    e.preventDefault(); stop(); hideHint(); if (sel) select(null);
    const k = e.deltaMode === 1 ? 16 : 1, dx = (e.shiftKey && !e.deltaX ? e.deltaY : e.deltaX) * k, dy = (e.shiftKey ? 0 : e.deltaY) * k;
    if (Math.abs(dx) > Math.abs(dy)) setYear(year - dx * rate() * .5); // the year follows your fingers
    else zoomAt(e.clientX, e.clientY, Math.exp(clamp(dy, -120, 120) * (e.ctrlKey ? .011 : .0028)));
  }, { passive: false });
  for (const g of ["gesturestart", "gesturechange"]) document.addEventListener(g, (e) => e.preventDefault()); // Safari's own page zoom

  function step(f, px = focus.x, py = focus.y) { // smooth zoom button
    stop(); hideHint(); select(null); const s = clamp(cam.s * f, MIN_S, fitS), gx = cam.x + (px - focus.x) * cam.s, gy = cam.y - (py - focus.y) * cam.s;
    const old = { ...cam }; Object.assign(cam, { x: gx - (px - focus.x) * s, y: gy + (py - focus.y) * s, s }); bound(); const b = { ...cam }; Object.assign(cam, old); flyTo(b, null, .38);
  }
  const scrub = (e) => { const r = tcv.getBoundingClientRect(); setYear(T0 + (e.clientX - r.left - 7) / (r.width - 14) * (T1 - T0)); };
  timeEl.addEventListener("pointerdown", (e) => { timeEl.setPointerCapture(e.pointerId); stop(); hideHint(); timeEl.dataset.on = 1; scrub(e); });
  timeEl.addEventListener("pointermove", (e) => { if (timeEl.dataset.on) scrub(e); });
  for (const t of ["pointerup", "pointercancel"]) timeEl.addEventListener(t, () => { delete timeEl.dataset.on; });
  const toggle = () => { hideHint(); const was = playing; stop(); if (!was) { if (year >= D.end - .1) year = D.start; playing = true; select(null); } wake(); };
  $("play").onclick = toggle; $("in").onclick = () => step(.5); $("out").onclick = () => step(2);
  $("home").onclick = () => { stop(); select(null); flyTo(home(), null, .9); };
  $("next").onclick = () => { const i = goal ? D.moments.indexOf(goal) + 1 : D.moments.findIndex((m) => m.play[1] > year + .3); goMoment(D.moments[i] || D.moments[0]); };
  addEventListener("keydown", (e) => {
    if ($("about").open || e.metaKey || e.ctrlKey || e.altKey) return;
    const y = { ArrowLeft: -1, ArrowRight: 1, PageDown: -10, PageUp: 10 }[e.key];
    if (y) { e.preventDefault(); stop(); hideHint(); setYear(Math.floor(year + 1e-6) + y * (e.shiftKey ? 10 : 1)); }
    else if (e.key === "Home" || e.key === "End") { stop(); hideHint(); setYear(e.key === "Home" ? D.start : D.end); }
    else if (e.key === "+" || e.key === "=") step(.5); else if (e.key === "-") step(2);
    else if (e.key === " " && e.target.tagName !== "BUTTON") { e.preventDefault(); toggle(); }
    else if (e.key === "Escape") select(null);
  });

  // ---------- about panel
  $("method").innerHTML = D.method.map((m) => `<li>${m}</li>`).join("");
  $("table").innerHTML = "<tr><th>Year</th><th>Miles</th></tr>" + D.table.map(([y, m]) => `<tr><td>${y}</td><td>${fmt(m)}</td></tr>`).join("");
  $("ev-src").innerHTML = D.moments.filter((m) => m.source.startsWith("http")).map((m) => `<a href="${m.source}">${m.when}</a>`).join(", ");
  $("about-btn").onclick = () => { stop(); $("about").showModal(); }; $("about-x").onclick = () => $("about").close();
  $("about").addEventListener("click", (e) => { if (e.target === $("about")) $("about").close(); });

  // ---------- start
  const fingers = matchMedia("(pointer: coarse)").matches;
  $("hint").innerHTML = (fingers ? [["Swipe sideways", "travel in time"], ["Swipe up", "zoom in"], ["Two fingers", "move the map"], ["Tap a line", "see its story"]] : [["Drag sideways", "travel in time"], ["Scroll", "zoom in"], ["Drag, zoomed in", "move the map"], ["Point at a line", "see its story"]]).map(([a, b]) => `<b>${a}</b><span>${b}</span>`).join("");
  const fail = (t) => { $("msg").textContent = t; };
  words(); layout(); addEventListener("resize", layout);
  window.rails = { ready: load().then(async () => {
    const near = pack(segments(0), true), far = pack(segments(1400), false);
    if (document.fonts) await Promise.race([document.fonts.ready, new Promise((r) => setTimeout(r, 1500))]);
    layout(); GL = makeGL(near, far);
    if (!GL) { fail("This map needs WebGL 2, which this browser doesn't offer. The numbers are under About the data."); return; }
    gl0.addEventListener("webglcontextlost", (e) => { e.preventDefault(); GL = null; cancelAnimationFrame(raf); raf = 0; });
    gl0.addEventListener("webglcontextrestored", () => { GL = makeGL(near, far); wake(); });
    $("msg").remove(); addEventListener("hashchange", () => { stop(); restore(); wake(); });
    if (restore()) hideHint(); else if (calm) { year = PEAK_T; $("hint").classList.remove("off"); } else { playing = true; setTimeout(() => { if (!touched) $("hint").classList.remove("off"); }, 1200); setTimeout(() => $("hint").classList.add("off"), 9000); }
    wake();
  }).catch((e) => { console.error(e); fail("The map didn't load. Check your connection and reload the page."); }),
  get state() { return { year, cam: { ...cam }, fitS, playing, flight: !!flight, quality, sel, moment: moment && moment.title, speed, goal: goal && goal.title, focus }; } };
})();
