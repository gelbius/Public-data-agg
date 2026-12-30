/* Dashboard 06: the ship logbook map. Built on the railroad map (dashboard 05): three stacked canvases for ground
   (coastlines), tracks (WebGL light) and labels (ship dots, names).
   Gestures: sideways = time, up/down = zoom, two fingers = pinch and move. With a mouse: wheel = zoom,
   drag = move the map once zoomed in (or time when the full map is showing). */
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
  const BG = "#07090d", CYAN = "#74e3ff", DIM = "#9aa2b6";
  const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
  const COL = D.colors.map(rgb), LIT = D.colors.map((h) => `rgb(${rgb(h).map((v) => Math.round(mix(v, 1, .35) * 255)).join()})`);
  const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const EPOCH = Date.UTC(D.start, 0, 1), dayDate = (n) => new Date(EPOCH + n * 864e5);
  const dayYear = (n) => { const d = dayDate(n), y = d.getUTCFullYear(), a = Date.UTC(y, 0, 1); return y + (d - a) / (Date.UTC(y + 1, 0, 1) - a); };
  const SHIPS = D.years, PEAK = Math.max(...SHIPS.map((v) => v[0] + v[1] + v[2] + v[3]));
  let only = -1, lent = false; // only: -1 = all four countries. lent: a caption picked the country, so moving on gives it back
  const giveBack = () => { if (lent) { only = -1; lent = false; } };

  // ---------- state. cam: centre in metres (EPSG:5070), s = metres per CSS pixel
  let W = 0, H = 0, dpr = 1, focus = { x: 0, y: 0, w: 0, h: 0 }, fitS = 30000, maxS = 30000;
  const WORLD = { x: 0, y: 300000, w: 34500000, h: 15600000 }, OCEANS = { x: 100000, y: 300000, w: 20600000, h: 15600000 }, MIN_S = 700; // phones open on the busy oceans
  let US = WORLD;
  const cam = { x: 0, y: WORLD.y, s: 30000 };
  let year = D.start, speed = 0, playing = false, flight = null, run = null, fling = 0;
  let B = null, R = null, GL = null, sel = null, dirty = true, touched = false, quality = 1;
  const sx = (x) => focus.x + (x - cam.x) / cam.s, sy = (y) => focus.y - (y - cam.y) / cam.s;
  const zoomed = () => cam.s < fitS * .93;

  // ---------- layout: the clear part of the screen the map should sit in
  function layout() {
    W = innerWidth; H = innerHeight; dpr = Math.min(devicePixelRatio || 1, 2.5);
    const wasFit = !GL || Math.abs(cam.s / fitS - 1) < .02; US = innerWidth < 700 ? OCEANS : WORLD;
    const foot = $("foot").getBoundingClientRect(), head = $("head").getBoundingClientRect();
    let l = 10, r = W - 10, t = head.bottom + 4, b = foot.top - 150;
    if (W >= 900 && H >= 560) { l = 410; r = W - 40; t = 60; b = foot.top - 16; }
    else if (H < 560) { l = 240; t = 40; b = foot.top; }
    focus = { x: (l + r) / 2, y: (t + b) / 2, w: r - l, h: Math.max(120, b - t) };
    fitS = Math.max(US.w / focus.w, US.h / focus.h); maxS = Math.max(fitS, WORLD.w / focus.w);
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
    cam.s = clamp(cam.s, MIN_S, maxS);
    const mx = Math.max(0, WORLD.w / 2 - focus.w * cam.s * .35), my = Math.max(0, WORLD.h / 2 - focus.h * cam.s * .35), k = clamp((fitS - cam.s) / (fitS * .12)), o = clamp((cam.s - fitS) / (maxS - fitS + 1));
    const hx = mix(US.x, WORLD.x, o); cam.x = clamp(cam.x, mix(hx, WORLD.x - mx, k), mix(hx, WORLD.x + mx, k)); cam.y = clamp(cam.y, WORLD.y - my * k, WORLD.y + my * k);
  }
  function zoomAt(px, py, f) { // keep the ground under (px, py) still
    const gx = cam.x + (px - focus.x) * cam.s, gy = cam.y - (py - focus.y) * cam.s;
    cam.s = clamp(cam.s * f, MIN_S, maxS);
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
    const [raw, base, voy] = await Promise.all([fetch("tracks.bin").then(ok).then(gz), ...["base.json", "voyages.json"].map((f) => fetch(f).then(ok).then((r) => r.json()))]);
    const nl = M.lines, nv = M.verts; let o = 0;
    const u16 = (n) => { const a = new Uint16Array(n); let v = 0; for (let i = 0; i < n; i++) { v = (v + raw[o + i] + (raw[o + n + i] << 8)) & 65535; a[i] = v; } o += 2 * n; return a; };
    const cnt = u16(nl), vid = u16(nl), qx = u16(nv), qy = u16(nv), day = u16(nv);
    const start = new Uint32Array(nl + 1); for (let i = 0; i < nl; i++) start[i + 1] = start[i] + cnt[i];
    const X = new Float32Array(nv), Y = new Float32Array(nv), T = new Float32Array(nv), last = day.reduce((a, b) => Math.max(a, b), 0), yr = new Float32Array(last + 1);
    for (let i = 0; i <= last; i++) yr[i] = dayYear(i);
    for (let i = 0; i < nv; i++) { X[i] = qx[i] * M.q + M.x0; Y[i] = qy[i] * M.q + M.y0; T[i] = yr[day[i]]; }
    const who = (l) => { const k = vid[l] * 6, v = voy.v, s = voy.s; return { nation: v[k], ship: s[v[k + 1]], captain: s[v[k + 2]], owner: s[v[k + 3]], from: s[v[k + 4]], to: s[v[k + 5]] }; };
    const nat = new Uint8Array(nl); for (let l = 0; l < nl; l++) nat[l] = voy.v[vid[l] * 6];
    R = { nl, nv, start, X, Y, T, day, nat, who };
    base.land = base.land.map((a) => Float32Array.from(a, (v) => v * 1000)); base.edge = [Float32Array.from(base.edge, (v) => v * 1000)];
    base.spots = base.places.map(([n, x, y, s], i) => [n, x * 1000, y * 1000, s, i]);
    for (const m of D.moments) m.lines = m.hero ? Array.from({ length: nl }, (_, l) => l).filter((l) => who(l).ship === m.hero && T[start[l]] < m.show[1] && T[start[l + 1] - 1] > m.show[0]) : [];
    B = base;
  }

  // one step per logged day, sorted by country and then date, so "Dutch ships up to 1762" is one unbroken run of the list
  function pack() {
    const { nl, nv, start, X, Y, T, nat } = R, n = nv - nl, a = new Uint32Array(n), c = new Uint8Array(n), ord = new Uint32Array(n); let k = 0;
    for (let l = 0; l < nl; l++) for (let i = start[l]; i < start[l + 1] - 1; i++) { a[k] = i; c[k] = nat[l]; ord[k] = k; k++; }
    ord.sort((p, q) => c[p] - c[q] || T[a[p]] - T[a[q]]);
    const buf = new Float32Array(n * 6), times = new Float32Array(n), runs = [0, 1, 2, 3].map(() => [n, 0]);
    for (let j = 0; j < n; j++) { const i = a[ord[j]], r = runs[c[ord[j]]]; buf.set([X[i], Y[i], X[i + 1], Y[i + 1], T[i], T[i + 1]], j * 6); times[j] = T[i]; r[0] = Math.min(r[0], j); r[1] = Math.max(r[1], j + 1); }
    return { buf, times, runs };
  }

  // ---------- the light: lines add up, then bloom
  function makeGL(data) {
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
      for (const l of [1, 2]) { gl.enableVertexAttribArray(l); gl.vertexAttribDivisor(l, 1); }
      return { ...m, vao, b };
    };
    const N = mesh(data);
    // each day's step: a white-hot tip where the ship is now, a wake that fades over a couple of years, and a faint trace that stays
    const line = prog(`layout(location=0)in vec2 q;layout(location=1)in vec4 s;layout(location=2)in vec2 t;
      uniform vec3 cam;uniform vec2 sc,mid;uniform float hw;out float vt,vd;
      void main(){vec2 A=mid+(s.xy-cam.xy)/cam.z,C=mid+(s.zw-cam.xy)/cam.z,d=C-A;float L=length(d);d=L>1e-4?d/L:vec2(1,0);vec2 n=vec2(-d.y,d.x);float e=hw+1.;
      vec2 p=mix(A,C,q.x)+d*(q.x*2.-1.)*.25+n*q.y*e;vd=q.y*e;vt=mix(t.x,t.y,q.x);gl_Position=vec4(p/sc*2.-1.,0,1);}`,
      `in float vt,vd;out vec4 o;uniform float hw,now,tau,rest,gain;uniform vec3 col;
      void main(){float cov=clamp(hw+.5-abs(vd),0.,1.);if(cov<=0.||vt>now)discard;float a=now-vt;
      float hot=exp(-a/tau),wake=exp(-a/(tau*7.));o=vec4((col*(rest+.42*wake+.8*hot)+vec3(1.,.95,.85)*.55*hot*hot)*cov*gain,1);}`);
    const full = "layout(location=0)in vec2 q;out vec2 v;void main(){v=vec2(q.x,q.y*.5+.5);gl_Position=vec4(q.x*2.-1.,q.y,0,1);}";
    const blur = prog(full, `in vec2 v;out vec4 o;uniform sampler2D s;uniform vec2 d;void main(){vec3 c=vec3(0);float w=0.;for(int i=-5;i<=5;i++){float k=exp(-float(i*i)/9.);c+=texture(s,v+d*float(i)).rgb*k;w+=k;}o=vec4(c/w,1);}`);
    const comp = prog(full, `in vec2 v;out vec4 o;uniform sampler2D s,b1,b2;uniform float gain;void main(){vec3 c=(texture(s,v).rgb+texture(b1,v).rgb*.44+texture(b2,v).rgb*.6)/gain;
      float L=max(c.r,max(c.g,c.b));vec3 h=c/max(L,1e-4);float k=1.-exp(-1.25*L),wh=smoothstep(2.6,9.,L)*.5;o=vec4(mix(h,vec3(1),wh)*k,k);}`);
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
    function draw(now, tau) {
      const k = w / W, m = cam.s / k, gain = hdr ? 1 : .3, deep = clamp(Math.log(fitS / cam.s) / Math.log(fitS / 3000)); // m = metres per real pixel
      gl.bindFramebuffer(gl.FRAMEBUFFER, T[0].f); gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT);
      gl.useProgram(line.p); const u = line.u;
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
      gl.uniform3f(u.cam, cam.x, cam.y, m); gl.uniform2f(u.sc, w, h); gl.uniform2f(u.mid, focus.x * k, h - focus.y * k);
      gl.uniform1f(u.hw, mix(.42, 1.1, deep) * Math.max(1, k / 2)); gl.uniform1f(u.now, now); gl.uniform1f(u.tau, tau); gl.uniform1f(u.gain, gain);
      gl.bindVertexArray(N.vao); gl.bindBuffer(gl.ARRAY_BUFFER, N.b);
      N.runs.forEach(([a, b], c) => {
        if (only >= 0 && only !== c) return;
        let lo = a, hi = b; while (lo < hi) { const q = (lo + hi) >> 1; if (N.times[q] <= now) lo = q + 1; else hi = q; }
        const n = lo - a, o = a * 24; if (!n) return;
        gl.uniform3fv(u.col, COL[c]); gl.uniform1f(u.rest, mix(.085, .3, deep) * (only >= 0 ? 1.3 : 1) * (1 - .55 * clamp((now - D.start) / 60)) * clamp(m / 30000 + .45, .45, 1.5));
        gl.vertexAttribPointer(1, 4, gl.FLOAT, false, 24, o); gl.vertexAttribPointer(2, 2, gl.FLOAT, false, 24, o + 16);
        gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, n);
      });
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
    poly(c, B.edge); c.fillStyle = "rgba(70,110,170,.07)"; c.fill();
    poly(c, B.land); c.fillStyle = "rgba(132,160,214,.17)"; c.fill("evenodd"); c.strokeStyle = "rgba(170,195,240,.34)"; c.lineWidth = zoomed() ? .9 : .5; c.stroke();
  }
  let hud = null;
  function hudBoxes() { // the words on screen: labels keep out of their way
    if (!hud) hud = [".bar > a", ".bar > button", "h1", "#year", "#miles", "#note", "#cap:not(.off)", "#foot"].flatMap((q) => [...document.querySelectorAll(q)]).map((e) => {
      const g = document.createRange(); g.selectNodeContents(e); const b = (e.id === "foot" ? e : g).getBoundingClientRect(); return [b.left - 8, b.top - 4, b.right + 8, e.id === "foot" ? H + 50 : b.bottom + 4]; });
    return hud.slice();
  }
  function drawLabels(now) {
    const c = lc; c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, H); c.lineJoin = "round";
    const trace = (l, upto, lw) => { // one track in white, up to a date
      const { start, X, Y, T } = R; c.beginPath(); c.moveTo(sx(X[start[l]]), sy(Y[start[l]]));
      for (let i = start[l] + 1; i < start[l + 1] && T[i] <= upto; i++) c.lineTo(sx(X[i]), sy(Y[i]));
      c.lineCap = "round"; c.strokeStyle = "rgba(7,9,13,.75)"; c.lineWidth = lw + 3.5; c.stroke(); c.strokeStyle = "#fff"; c.lineWidth = lw; c.stroke();
    };
    if (moment) for (const l of moment.lines) if (R.T[R.start[l]] <= now) trace(l, now, 1.8);
    if (sel) trace(sel.l, 9999, 2.5);
    for (const [l, x, y] of afloat(now)) { // ships at sea on this day
      const X = sx(x), Y = sy(y); if (X < 0 || X > W || Y < 0 || Y > H) continue;
      const big = moment && moment.lines.includes(l); c.fillStyle = BG; c.beginPath(); c.arc(X, Y, big ? 6.5 : 3.6, 0, 7); c.fill();
      c.fillStyle = big ? "#fff" : LIT[R.nat[l]]; c.beginPath(); c.arc(X, Y, big ? 4.5 : 2.3, 0, 7); c.fill();
    }
    const boxes = hudBoxes(), hits = (b) => boxes.some((o) => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1]);
    const budget = fitS / cam.s, small = W < 700, max = budget < 1.4 ? (small ? 3 : 9) : budget < 2.6 ? 18 : 999;
    c.font = `600 ${small ? 12 : 13}px Manrope, system-ui, sans-serif`;
    for (const [n, x, y, al, rank] of B.spots) {
      if (rank > max) break;
      const X = sx(x), Y = sy(y); if (X < 4 || X > W - 4 || Y < 0 || Y > H) continue;
      const w = c.measureText(n).width, sides = al === "l" ? ["l", "r"] : al === "b" ? ["b", "r", "l"] : ["r", "l"]; let put = null;
      for (const s of sides) {
        const L = s === "r" ? X + 8 : s === "l" ? X - 8 - w : X - w / 2, T = s === "b" ? Y + 7 : Y - 8, b = [L - 4, T - 2, L + w + 4, T + 17];
        if (L < 4 || L + w > W - 4 || hits(b)) continue; put = [L, T, b]; break;
      }
      if (!put || hits([X - 4, Y - 4, X + 4, Y + 4])) continue;
      boxes.push(put[2], [X - 5, Y - 5, X + 5, Y + 5]); c.globalAlpha = .92;
      c.fillStyle = BG; c.beginPath(); c.arc(X, Y, 4, 0, 7); c.fill(); c.fillStyle = "#f5f7fc"; c.beginPath(); c.arc(X, Y, 2.4, 0, 7); c.fill();
      c.lineWidth = 4; c.strokeStyle = "rgba(7,9,13,.85)"; c.strokeText(n, put[0], put[1] + 12); c.fillText(n, put[0], put[1] + 12);
    }
    c.globalAlpha = 1;
  }

  // ships at sea on a given day, with their place between two log entries
  let aKey = "", aList = [];
  function afloat(now) {
    const key = now + "/" + only; if (key === aKey) return aList; aKey = key; aList = [];
    const { nl, start, X, Y, T, nat } = R;
    for (let l = 0; l < nl; l++) {
      let lo = start[l], hi = start[l + 1] - 1; if (T[lo] > now || T[hi] < now || (only >= 0 && nat[l] !== only)) continue;
      while (hi - lo > 1) { const m = (lo + hi) >> 1; if (T[m] <= now) lo = m; else hi = m; }
      const u = clamp((now - T[lo]) / (T[hi] - T[lo] || 1)); aList.push([l, mix(X[lo], X[hi], u), mix(Y[lo], Y[hi], u), lo]);
    }
    return aList;
  }

  // ---------- timeline: ships in the logs each year, stacked by country
  const T0 = D.start, T1 = Math.ceil(D.end), tx = (t, w) => 7 + (t - T0) / (T1 - T0) * (w - 14);
  function drawTime() {
    const c = tc, w = tcv.width / dpr, h = tcv.height / dpr, y0 = h - 22, top = 12;
    c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, w, h);
    const bw = (w - 14) / (T1 - T0), gap = bw > 5 ? 1.5 : .6, scale = (y0 - top) / (only < 0 ? PEAK : Math.max(...SHIPS.map((v) => v[only])));
    SHIPS.forEach((v, i) => {
      let y = y0; c.globalAlpha = i + T0 <= year ? 1 : .32;
      for (let n = 0; n < 4; n++) { if (only >= 0 && n !== only || !v[n]) continue; const k = v[n] * scale; c.fillStyle = LIT[n]; c.fillRect(tx(T0 + i, w), y - k, bw - gap, Math.max(.6, k - (k > 4 ? 1 : 0))); y -= k; }
    });
    c.globalAlpha = 1; c.fillStyle = "rgba(255,255,255,.2)"; c.fillRect(tx(T0, w), y0, w - 14, 1);
    c.font = `400 12px "IBM Plex Mono", monospace`; c.textAlign = "center"; c.fillStyle = DIM;
    for (const y of [1760, 1780, 1800, 1820, 1840]) { c.fillRect(tx(y, w), y0, 1, 6); c.fillText(y, tx(y, w), y0 + 19); }
    c.fillStyle = "#fff"; for (const m of D.moments) { c.globalAlpha = m === moment ? 1 : .55; c.beginPath(); c.arc(tx((m.play[0] + m.play[1]) / 2, w), y0, m === moment ? 3.4 : 2.2, 0, 7); c.fill(); } c.globalAlpha = 1;
    const X = tx(year, w); c.fillStyle = "#fff"; c.shadowColor = CYAN; c.shadowBlur = 12; c.fillRect(X - 1, 4, 2, y0 - 4); c.beginPath(); c.arc(X, 7, 6, 0, 7); c.fill(); c.shadowBlur = 0;
  }

  // ---------- words
  let moment = null, shown = {};
  const put = (k, v, f) => { if (shown[k] !== v) { shown[k] = v; f(v); } };
  function words() {
    const y = Math.floor(year + 1e-6), all = year >= D.end, v = all ? D.ships : SHIPS[y - D.start], n = only < 0 ? v[0] + v[1] + v[2] + v[3] : v[only];
    put("y", y, (v) => { $("year").firstElementChild.textContent = v; timeEl.setAttribute("aria-valuenow",  v); });
    put("mo", speed > 3 || all ? "" : MON[clamp(Math.floor((year - y) * 12 + 1e-4), 0, 11)], (v) => { $("year").lastElementChild.textContent = v; });
    put("m", [n, only, y, all].join(), () => { $("miles").firstElementChild.textContent = n; $("miles").lastElementChild.textContent = `${only < 0 ? "" : D.names[only] + " "}ship${n === 1 ? "" : "s"} in ${all ? "all the logs" : "the logs"}`; timeEl.setAttribute("aria-valuetext", `${y}, ${n} ships`); });
    put("by", [y, all].join(), () => { [...$("key").children].forEach((b, i) => { b.lastElementChild.innerHTML = `${v[i]}<em> ship${v[i] === 1 ? "" : "s"}</em>`; }); });
    put("o", only, (o) => { hud = null; $("key").classList.toggle("solo", o >= 0); [...$("key").children].forEach((b, i) => b.setAttribute("aria-pressed", i === o)); });
    moment = D.moments.find((m) => year >= m.show[0] && year <= m.show[1] && (only < 0 || m.only == null || m.only === only)) || null;
    const say = year >= D.finale.show[0] ? D.finale : moment;
    put("c", say && say.title + only, () => { const v = say; hud = null; const c = $("cap"); c.classList.toggle("off", !v); if (v) { c.children[0].textContent = v.when; c.children[1].textContent = v === D.finale ? v.title.replace("{days}", fmt(only < 0 ? D.days.reduce((a, b) => a + b) : D.days[only])) : v.title; c.children[2].textContent = v.text; } });
    const away = Math.abs(cam.s / fitS - 1) > .02; put("z", [away, cam.s >= maxS * .99, cam.s <= MIN_S * 1.01].join(), () => { $("home").hidden = !away; $("out").disabled = cam.s >= maxS * .99; $("in").disabled = cam.s <= MIN_S * 1.01; });
    put("p", playing, (v) => { $("play").innerHTML = v ? '<svg viewBox="0 0 24 24"><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/></svg>' : '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>'; $("play").setAttribute("aria-label", v ? "Pause" : "Play"); });
  }

  // ---------- which ship is this? Ships at sea right now win; otherwise the nearest line, favouring recent ones
  function pick(px, py, reach) {
    const { X, Y, T, start, nl, nat } = R, gx = cam.x + (px - focus.x) * cam.s, gy = cam.y - (py - focus.y) * cam.s, r = reach * cam.s;
    let best = r, hit = null;
    for (const [l, x, y, v] of afloat(year)) { const d = Math.hypot(x - gx, y - gy); if (d < best) { best = d; hit = { l, v }; } }
    if (hit) return hit;
    best = 1e9;
    for (let l = 0; l < nl; l++) {
      if ((only >= 0 && nat[l] !== only) || T[start[l]] > year) continue;
      for (let v = start[l]; v < start[l + 1] - 1 && T[v] <= year; v++) {
        const ax = X[v] - gx, ay = Y[v] - gy, bx = X[v + 1] - gx, by = Y[v + 1] - gy;
        if ((ax > r && bx > r) || (ax < -r && bx < -r) || (ay > r && by > r) || (ay < -r && by < -r)) continue;
        const dx = bx - ax, dy = by - ay, u = clamp(-(ax * dx + ay * dy) / (dx * dx + dy * dy || 1)), d = Math.hypot(ax + u * dx, ay + u * dy);
        const score = d / r + (year - T[v]) * .02; if (d < r && score < best) { best = score; hit = { l, v: v + (u > .5 ? 1 : 0) }; }
      }
    }
    return hit;
  }
  function select(hit, px, py) {
    if ((hit && sel && hit.l === sel.l && hit.v === sel.v) || (!hit && !sel)) return;
    sel = hit; const tip = $("tip"); tip.hidden = !hit; wake(); if (!hit) return;
    const w = R.who(hit.l), d = dayDate(R.day[hit.v]); tip.textContent = "";
    const add = (t, c) => { const e = document.createElement(c || "span"); e.textContent = t; tip.append(e); return e; };
    add(w.ship, "b");
    const s = add(""); s.className = "s"; s.innerHTML = `<i style="--k:${LIT[w.nation]}"></i>`; s.append([D.names[w.nation], w.owner].filter(Boolean).join(", "));
    if (w.captain) add("Captain " + w.captain);
    if (w.from || w.to) add(w.from && w.to ? `${w.from} to ${w.to}` : w.from ? `From ${w.from}` : `To ${w.to}`);
    add(`Here ${MON[d.getUTCMonth()]} ${d.getUTCDate()}, ${d.getUTCFullYear()}`);
    const r = tip.getBoundingClientRect(); let x = px + 16, y = py - r.height - 14; if (x + r.width > W - 10) x = px - r.width - 16; if (y < 10) y = py + 20;
    tip.style.transform = `translate(${Math.round(clamp(x, 10, W - r.width - 10))}px,${Math.round(y)}px)`; $("live").textContent = [...tip.children].map((e) => e.textContent).join(". ");
  }

  // ---------- motion
  const pace = 1.5; // years per second when playing
  let raf = 0, before = 0, slow = 0, settle = 0, lightKey = "", busy = false;
  function light(tau) { // skip the heavy work when nothing about the light changed (e.g. only a pin is pulsing)
    const k = [year, tau.toFixed(3), cam.x, cam.y, cam.s, W, H, gl0.width, only].join(); if (k === lightKey) return; lightKey = k; GL.draw(year, tau);
  }
  function wake() { dirty = true; if (!raf && !busy && GL && B) { before = 0; raf = requestAnimationFrame(frame); } }
  function frame(now) {
    const dt = before ? clamp((now - before) / 1000, .001, .1) : 1 / 60, real = before ? now - before : 0; before = now; raf = 0; dirty = false; busy = true;
    const y0 = year;
    if (flight) {
      flight.t += dt / flight.d; const f = flight, u = ease(clamp(f.t)), s = Math.exp(mix(Math.log(f.a.s), Math.log(f.b.s), u) + f.lift * Math.sin(Math.PI * clamp(f.t)));
      const v = Math.abs(f.a.s - f.b.s) < 1 ? u : (Math.exp(mix(Math.log(f.a.s), Math.log(f.b.s), u)) - f.a.s) / (f.b.s - f.a.s); // pan in step with zoom
      cam.x = mix(f.a.x, f.b.x, v); cam.y = mix(f.a.y, f.b.y, v); cam.s = Math.min(maxS, s); if (f.year != null) year = mix(f.y0, f.year, u);
      if (f.t >= 1) { flight = null; cam.s = f.b.s; cam.x = f.b.x; cam.y = f.b.y; bound(); if (f.then) f.then(); }
    } else if (run) { year += (run.to - run.from) / run.secs * dt; if (year >= Math.min(run.to, D.end)) { year = Math.min(run.to, D.end); run = null; playing = false; } }
    else if (playing) { year += pace * dt; if (year >= D.end) { year = D.end; playing = false; } }
    else if (fling) { year = clamp(year + fling * dt, D.start, D.end); fling *= Math.exp(-dt * 4.5); if (Math.abs(fling) < .5 || year === D.start || year === D.end) fling = 0; }
    speed = mix(speed, Math.abs(year - y0) / dt, .25); if (year !== y0) settle = 0; else settle += dt;
    const tau = clamp(speed * .2, .16, 1.6);
    words(); drawGround(); light(tau); drawLabels(year); drawTime();
    // hold a steady frame rate: draw fewer pixels if this device can't keep up, sharpen again at rest
    busy = false;
    const moving = playing || flight || run || fling || drag.on || settle < .7;
    if (real && moving && !document.hidden) { slow = mix(slow, real, .12); if (slow > 40 && quality > .5) { quality = Math.max(.5, quality - .25); slow = 16; GL.size(quality); lightKey = ""; } }
    if (moving && sharp) { sharp = false; if (quality < 1) { GL.size(quality); lightKey = ""; } }
    if (!moving && !sharp) { sharp = true; if (quality < 1) { GL.size(1); lightKey = ""; light(tau); } }
    if (moving || dirty) raf = raf || requestAnimationFrame(frame); else if (!raf) save();
  }
  let sharp = false, goal = null;
  function stop() { goal = null; playing = false; run = null; flight = null; fling = 0; }
  function setYear(y) { giveBack(); year = clamp(y, D.start, D.end); if (sel) select(null); wake(); }
  function flyTo(b, y, d, then) {
    if (calm) { Object.assign(cam, b); if (y != null) year = y; bound(); wake(); if (then) then(); return; }
    const far = Math.hypot(b.x - cam.x, b.y - cam.y) / Math.max(b.s, cam.s) / focus.w;
    flight = { t: 0, d, a: { ...cam }, b, y0: year, year: y, lift: clamp(far - .3, 0, 1.6) * .55, then }; wake();
  }
  const home = () => ({ x: US.x, y: US.y, s: fitS });
  const PX = (lon, lat) => { // Equal Earth projection, same as tools/ships/prepare.py
    const A = [1.340264, -.081106, .000893, .003796], t = Math.asin(Math.sqrt(3) / 2 * Math.sin(lat * Math.PI / 180)), a = t * t, b = a * a * a, r = 6371007;
    return [r * 2 * Math.sqrt(3) * (lon - M.lon0) * Math.PI / 180 * Math.cos(t) / (3 * (9 * A[3] * a * b + 7 * A[2] * b + 3 * A[1] * a + A[0])), r * t * (A[0] + A[1] * a + b * (A[2] + A[3] * a))];
  };
  function box([w, s, e, n]) { const m = (n + s) / 2, l = PX(w, m)[0], r = PX(e, m)[0], b = PX(0, s)[1], t = PX(0, n)[1]; return { x: (l + r) / 2, y: (b + t) / 2, s: clamp(Math.max((r - l) / focus.w, (t - b) / focus.h), MIN_S, fitS) }; }
  function goMoment(m) {
    stop(); select(null); hideHint(); goal = m; only = m.only ?? -1; lent = m.only != null;
    const v = m.view === "world" ? { x: WORLD.x, y: WORLD.y, s: maxS } : m.view ? box(m.view) : home();
    flyTo(v, m.play[0], 1.9, () => { if (calm) { setYear(m.play[1]); return; } run = { from: m.play[0], to: m.play[1], secs: m.secs }; playing = true; wake(); });
    $("live").textContent = `${m.when}. ${m.title}. ${m.text}`;
  }

  // ---------- shareable address: #1869/x/y/zoom
  let saveT = 0;
  function save() { clearTimeout(saveT); saveT = setTimeout(() => { if (touched) history.replaceState(null, "", `#${year.toFixed(1)}` + (Math.abs(cam.s / fitS - 1) > .02 ? `/${Math.round(cam.x / 1000)}/${Math.round(cam.y / 1000)}/${(fitS / cam.s).toFixed(2)}` : "")); }, 250); }
  function restore() {
    const p = location.hash.slice(1).split("/").map(Number); if (!p[0] || p.some(isNaN)) return false;
    year = clamp(p[0], D.start, D.end); if (p.length === 4) { cam.x = p[1] * 1000; cam.y = p[2] * 1000; cam.s = clamp(fitS / p[3], MIN_S, maxS); bound(); } return true;
  }

  // ---------- fingers, mouse, keys
  const drag = { on: false }, pts = new Map(), YEARS = 30; // one full swipe across a phone = 30 years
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
    if (drag.mode === "time" && e.timeStamp - drag.at < 60 && !calm) fling = clamp(drag.v, -30, 30);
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
    stop(); hideHint(); select(null); const s = clamp(cam.s * f, MIN_S, maxS), gx = cam.x + (px - focus.x) * cam.s, gy = cam.y - (py - focus.y) * cam.s;
    const old = { ...cam }; Object.assign(cam, { x: gx - (px - focus.x) * s, y: gy + (py - focus.y) * s, s }); bound(); const b = { ...cam }; Object.assign(cam, old); flyTo(b, null, .38);
  }
  const scrub = (e) => { const r = tcv.getBoundingClientRect(); setYear(T0 + (e.clientX - r.left - 7) / (r.width - 14) * (T1 - T0)); };
  timeEl.addEventListener("pointerdown", (e) => { timeEl.setPointerCapture(e.pointerId); stop(); hideHint(); timeEl.dataset.on = 1; scrub(e); });
  timeEl.addEventListener("pointermove", (e) => { if (timeEl.dataset.on) scrub(e); });
  for (const t of ["pointerup", "pointercancel"]) timeEl.addEventListener(t, () => { delete timeEl.dataset.on; });
  const toggle = () => { hideHint(); const was = playing; stop(); if (!was) { giveBack(); if (year >= D.end - .1) year = D.start; playing = true; select(null); } wake(); };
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

  // ---------- countries: tap one to see it alone, tap again for all four
  $("key").innerHTML = D.names.map((n, i) => `<button type="button" aria-pressed="false" style="--k:${LIT[i]}"><i></i>${n}<span></span></button>`).join("");
  [...$("key").children].forEach((b, i) => { b.onclick = () => { hideHint(); select(null); lent = false; only = only === i ? -1 : i; wake(); }; });

  // ---------- about panel
  $("method").innerHTML = D.method.map((m) => `<li>${m}</li>`).join("");
  $("table").innerHTML = `<tr><th>Decade</th>${D.names.map((n) => `<th>${n}</th>`).join("")}</tr>` + D.table.map(([y, ...m]) => `<tr><td>${y}</td>${m.map((v) => `<td>${fmt(v)}</td>`).join("")}</tr>`).join("");
  $("ev-src").innerHTML = D.moments.filter((m) => m.source.startsWith("http")).map((m) => `<a href="${m.source}">${m.when}</a>`).join(", ");
  $("about-btn").onclick = () => { stop(); $("about").showModal(); }; $("about-x").onclick = () => $("about").close();
  $("about").addEventListener("click", (e) => { if (e.target === $("about")) $("about").close(); });

  // ---------- start
  const fingers = matchMedia("(pointer: coarse)").matches;
  $("hint").innerHTML = (fingers ? [["Swipe sideways", "travel in time"], ["Swipe up", "zoom in"], ["Two fingers", "move the map"], ["Tap a line", "meet the ship"]] : [["Drag sideways", "travel in time"], ["Scroll", "zoom in"], ["Drag, zoomed in", "move the map"], ["Point at a line", "meet the ship"]]).map(([a, b]) => `<b>${a}</b><span>${b}</span>`).join("");
  const fail = (t) => { $("msg").textContent = t; };
  words(); layout(); addEventListener("resize", layout);
  window.ships = { ready: load().then(async () => {
    const data = pack();
    if (document.fonts) await Promise.race([document.fonts.ready, new Promise((r) => setTimeout(r, 1500))]);
    layout(); GL = makeGL(data);
    if (!GL) { fail("This map needs WebGL 2, which this browser doesn't offer. The numbers are under About the data."); return; }
    gl0.addEventListener("webglcontextlost", (e) => { e.preventDefault(); GL = null; cancelAnimationFrame(raf); raf = 0; });
    gl0.addEventListener("webglcontextrestored", () => { GL = makeGL(data); wake(); });
    $("msg").remove(); addEventListener("hashchange", () => { stop(); restore(); wake(); });
    if (restore()) hideHint(); else if (calm) { year = D.end; $("hint").classList.remove("off"); } else { playing = true; setTimeout(() => { if (!touched) $("hint").classList.remove("off"); }, 1200); setTimeout(() => $("hint").classList.add("off"), 9000); }
    wake();
  }).catch((e) => { console.error(e); fail("The map didn't load. Check your connection and reload the page."); }),
  get state() { return { year, cam: { ...cam }, fitS, playing, flight: !!flight, quality, sel, moment: moment && moment.title, speed, goal: goal && goal.title, focus, only }; } };
})();
