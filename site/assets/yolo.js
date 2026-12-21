/* YOLO mode: one button flips the whole site into "the loom", a night-black alter ego
   inspired by Phase Loom from the Astra Interaction Atlas (gelbius-foundry.github.io/
   astra-interaction-atlas). Luminous threads that bend toward your pointer fill the
   background, cards turn to glass, charts glow, a ticker runs the page's key numbers,
   and dragging sideways across a line chart plays its data as sound.

   It is a skin over the same page: it swaps design tokens (yolo.css) and redraws the
   charts, so every number stays exactly as computed. On by default, remembered per
   browser, and Esc (or the button) returns to the forest. Reduced motion is respected. */
(function () {
  "use strict";

  const root = document.documentElement;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  const finePointer = matchMedia("(hover: hover) and (pointer: fine)");
  const isOn = () => root.hasAttribute("data-yolo");
  const store = {
    // YOLO is the default look: only an explicit "back to the forest" ("0") turns it off
    get() { try { return localStorage.getItem("yolo") !== "0"; } catch (e) { return true; } },
    set(v) { try { localStorage.setItem("yolo", v ? "1" : "0"); } catch (e) { /* storage blocked: fine */ } },
  };

  function loadFonts() {
    if (document.getElementById("yolo-fonts")) return;
    const l = document.createElement("link");
    l.id = "yolo-fonts"; l.rel = "stylesheet";
    l.href = "https://fonts.googleapis.com/css2?family=Anton&family=Manrope:wght@400;500;650;750;800&display=swap";
    document.head.appendChild(l);
  }

  /* ---------- the loom: a WebGL field of light threads behind the page */
  const loom = (() => {
    let canvas, gl, raf = 0, running = false, u = {}, scale = 0.6;
    const t0 = performance.now();
    const hand = [0.5, 0.45], target = [0.5, 0.45];
    let energy = 0, kick = 0, scroll = 0, flow = 0, lastY = window.scrollY, tone = 0;

    const FRAG = `precision highp float;
      uniform vec2 size, hand; uniform float t, energy, flow, tone;
      float hash(vec2 p) { return fract(sin(dot(p, vec2(23.52, 67.13))) * 1754.327); }
      vec3 pal(float k) {             // cyan -> violet -> pink -> coral -> back
        k = fract(k) * 4.;
        vec3 a = vec3(.49, .87, 1.), b = vec3(.66, .5, 1.), c = vec3(1., .5, .76), d = vec3(1., .55, .38);
        return k < 1. ? mix(a, b, k) : k < 2. ? mix(b, c, k - 1.) : k < 3. ? mix(c, d, k - 2.) : mix(d, a, k - 3.);
      }
      void main() {
        vec2 uv = gl_FragCoord.xy / size;
        float asp = size.x / size.y;
        vec2 p = vec2((uv.x - .5) * asp, uv.y - .5);
        vec2 h = vec2((hand.x - .5) * asp, (1. - hand.y) - .5);
        vec2 v = p - h;
        float pull = energy * exp(-5. * dot(v, v));
        vec3 col = vec3(.012, .014, .022);
        for (int i = 0; i < 16; i++) {
          float fi = float(i), k = fi / 15.;
          float ph = fi * .41 + flow;
          float y = (k - .5) * .78
            + .17 * sin(p.x * 1.25 + t * .19 + ph * 2.1)
            + .06 * sin(p.x * 3.3 - t * .31 + ph * 4.7)
            + .02 * sin(p.x * 8.1 + t * .7 + fi);
          y += (h.y - y) * pull * .9;                                    // plucked toward your pointer
          float w = .0011 + .0016 * abs(sin(p.x * 2.6 + t * .35 + fi * 1.3));   // twisted ribbon
          float d = abs(p.y - y);
          float core = smoothstep(w * 2.2, 0., d);
          float halo = .0032 / (d + .006);
          float pulse = .55 + .45 * sin(fi * 2.13 + t * .42);
          col += pal(k * .85 + p.x * .07 + t * .015 + tone) * (core * 1.1 + halo * .16) * pulse * (1. + 1.6 * pull);
        }
        vec2 grid = (p + .006 * t * vec2(.29, .6)) * 46.;
        float z = hash(floor(grid));
        float dust = 1. - smoothstep(0., .02 + .04 * z, length(fract(grid) - .5));
        col += dust * z * z * z * (.5 + .45 * sin(t * 1.3 + z * 60.)) * vec3(.55, .72, 1.) * .7;
        col += pal(tone + .1) * pull * .05 / (length(v) + .06);
        col *= 1. - .62 * length(p * vec2(.55, 1.05));
        gl_FragColor = vec4(1. - exp(-col * 1.25), 1.);
      }`;

    function init() {
      canvas = document.createElement("canvas");
      canvas.className = "yolo-loom";
      canvas.setAttribute("aria-hidden", "true");
      document.body.prepend(canvas);
      gl = canvas.getContext("webgl", { alpha: false, antialias: false, powerPreference: "low-power" });
      if (!gl) { canvas.classList.add("no-gl"); return; }
      const prog = gl.createProgram();
      const sh = (type, src) => {
        const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
        gl.attachShader(prog, s);
      };
      try {
        sh(gl.VERTEX_SHADER, "attribute vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }");
        sh(gl.FRAGMENT_SHADER, FRAG);
      } catch (e) { gl = null; canvas.classList.add("no-gl"); return; }
      gl.linkProgram(prog); gl.useProgram(prog);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      const loc = gl.getAttribLocation(prog, "p");
      gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
      ["size", "hand", "t", "energy", "flow", "tone"].forEach((n) => { u[n] = gl.getUniformLocation(prog, n); });
      resize();
    }
    function resize() {
      if (!canvas) return;
      scale = window.innerWidth < 700 ? 0.5 : 0.6;   // soft threads, cheap pixels
      const w = Math.max(2, Math.round(canvas.clientWidth * scale)), h = Math.max(2, Math.round(canvas.clientHeight * scale));
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      if (!running) frame(performance.now(), true);
    }
    function frame(now, once) {
      if (!gl) return;
      const t = reduce.matches ? 14 : (now - t0) / 1000;
      hand[0] += (target[0] - hand[0]) * 0.12;
      hand[1] += (target[1] - hand[1]) * 0.12;
      energy += (Math.min(1, kick) - energy) * 0.08;
      kick *= 0.94;
      flow += (scroll - flow) * 0.06;
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.uniform2f(u.size, canvas.width, canvas.height);
      gl.uniform2f(u.hand, hand[0], hand[1]);
      gl.uniform1f(u.t, t); gl.uniform1f(u.energy, energy); gl.uniform1f(u.flow, flow); gl.uniform1f(u.tone, tone);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      if (!once && running) raf = requestAnimationFrame((n) => frame(n));
    }
    function start() {
      if (!canvas) init();
      if (!gl || running || reduce.matches || document.hidden) { resize(); return; }
      running = true; raf = requestAnimationFrame((n) => frame(n));
    }
    function stop() { running = false; cancelAnimationFrame(raf); }

    window.addEventListener("pointermove", (e) => {
      if (!isOn()) return;
      target[0] = e.clientX / window.innerWidth; target[1] = e.clientY / window.innerHeight;
      kick = Math.min(1.2, kick + 0.06);
    }, { passive: true });
    window.addEventListener("scroll", () => {
      if (!isOn()) return;
      const y = window.scrollY; scroll += (y - lastY) * 0.0016; lastY = y;
    }, { passive: true });
    window.addEventListener("resize", () => isOn() && resize());
    document.addEventListener("visibilitychange", () => { if (!isOn()) return; document.hidden ? stop() : start(); });

    // the sound engine drives the threads while a chart is being played
    function pluck(x, y, hue) { target[0] = x; target[1] = y; kick = 1.2; tone = hue; }
    return { start, stop, pluck };
  })();

  /* ---------- play the data: drag sideways across a line chart to hear it */
  const sound = (() => {
    let ctx, gain, filter, voices, muted = false;
    const CHORD = [1, 1.5, 2, 3.01];   // Phase Loom's "Glass" voice
    function ensure() {
      if (ctx) return true;
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return false;
      ctx = new AC();
      gain = ctx.createGain(); gain.gain.value = 0; gain.connect(ctx.destination);
      filter = ctx.createBiquadFilter(); filter.type = "lowpass"; filter.connect(gain);
      voices = CHORD.map(() => { const o = ctx.createOscillator(); o.type = "sine"; o.connect(filter); o.start(); return o; });
      return true;
    }
    function play(norm, bright) {
      if (muted || !ensure()) return null;
      if (ctx.state === "suspended") ctx.resume();
      const f = 98 * 2 ** (norm * 2.6), at = ctx.currentTime;
      voices.forEach((o, i) => o.frequency.setTargetAtTime(f * CHORD[i], at, 0.035));
      gain.gain.setTargetAtTime(0.055, at, 0.03);
      filter.frequency.setTargetAtTime(320 + 3400 * bright * bright, at, 0.05);
      return f;
    }
    function release() { if (ctx) gain.gain.setTargetAtTime(0, ctx.currentTime, 0.14); }
    function setMuted(m) { muted = m; if (m) release(); }
    function close() { release(); }
    return { play, release, setMuted, close, get muted() { return muted; } };
  })();

  // the value of the first visible line series at the pointer's date, scaled 0-1 within that series
  function sample(chart, px, py) {
    if (!chart.containPixel({ gridIndex: 0 }, [px, py])) return null;
    const xv = chart.convertFromPixel({ gridIndex: 0 }, [px, py])[0];
    const opt = chart.getOption();
    const sel = (opt.legend && opt.legend[0] && opt.legend[0].selected) || {};
    const s = (opt.series || []).find((x) => x.type === "line" && x.name && !String(x.name).startsWith("_")
      && sel[x.name] !== false && Array.isArray(x.data) && x.data.length > 1);
    if (!s) return null;
    let best = null, bd = Infinity, lo = Infinity, hi = -Infinity;
    for (const r of s.data) {
      const pt = Array.isArray(r) ? r : r && r.value;
      if (!pt || pt[1] == null || isNaN(pt[1])) continue;
      const v = +pt[1];
      lo = Math.min(lo, v); hi = Math.max(hi, v);
      const d = Math.abs(+new Date(pt[0]) - xv);
      if (d < bd) { bd = d; best = v; }
    }
    return best == null ? null : { norm: (best - lo) / ((hi - lo) || 1), name: s.name };
  }

  function wireCharts(hudText) {
    document.querySelectorAll(".chart").forEach((el) => {
      let playing = false;
      const getChart = () => window.echarts && window.echarts.getInstanceByDom(el);
      const go = (e) => {
        const chart = getChart(); if (!chart) return;
        const r = el.getBoundingClientRect();
        const hit = sample(chart, e.clientX - r.left, e.clientY - r.top);
        if (!hit) { sound.release(); return; }
        const f = sound.play(hit.norm, 1 - (e.clientY - r.top) / r.height);
        loom.pluck(e.clientX / window.innerWidth, e.clientY / window.innerHeight, hit.norm * 0.8);
        hudText(f ? `♪ ${hit.name} · ${Math.round(f)} Hz` : `${hit.name}`);
      };
      el.addEventListener("pointerdown", (e) => {
        if (!isOn() || e.button > 0) return;
        playing = true; go(e);
      });
      el.addEventListener("pointermove", (e) => { if (isOn() && playing) go(e); });
      const end = () => { if (!playing) return; playing = false; sound.release(); hudText(null); };
      ["pointerup", "pointercancel", "pointerleave"].forEach((n) => el.addEventListener(n, end));
    });
  }

  /* ---------- the stage: button, ticker, HUD, reveals, glass light, decoding numbers */
  const bar = document.querySelector(".topbar .wrap");
  if (!bar) return;
  const btn = document.createElement("button");
  btn.type = "button"; btn.className = "yolo-btn"; btn.id = "yolo-btn";
  btn.innerHTML = '<span class="yolo-ring" aria-hidden="true"></span><span class="yolo-star" aria-hidden="true">✦</span><span class="yolo-label">YOLO</span>';
  bar.insertBefore(btn, document.getElementById("theme-btn"));

  // ticker: the page's own key numbers, running like a stock tape under the top bar
  const ticker = document.createElement("div");
  ticker.className = "yolo-ticker"; ticker.setAttribute("aria-hidden", "true");
  function buildTicker() {
    const items = [];
    document.querySelectorAll(".tile").forEach((t) => {
      const l = t.querySelector(".label"), v = t.querySelector(".value");
      if (l && v && v.textContent.trim()) items.push([l.textContent.trim(), v.textContent.trim()]);
    });
    document.querySelectorAll(".stat").forEach((t) => {
      const l = t.querySelector(".l"), v = t.querySelector(".v");
      if (l && v && v.textContent.trim()) items.push([l.textContent.trim(), v.textContent.trim()]);
    });
    if (items.length < 3) {   // pages without number tiles: run the section headlines instead
      document.querySelectorAll(".section h2").forEach((h) => { const s = h.textContent.trim(); if (s) items.push(["", s]); });
    }
    if (items.length < 2) { ticker.hidden = true; return; }
    const run = items.slice(0, 14).map(([l, v], i) =>
      `<span class="tk k${i % 6}">${l ? `<i>${window.viz ? viz.esc(l) : l}</i>` : ""}<b>${window.viz ? viz.esc(v) : v}</b></span>`).join("");
    ticker.innerHTML = `<div class="yolo-track">${run}${run}</div>`;
    ticker.style.setProperty("--dur", `${Math.max(30, items.length * 6)}s`);
  }
  document.querySelector(".topbar").after(ticker);

  // HUD: how to play the charts, and what is playing
  let hud = null, hudMsg = null, hudIdle = "";
  if (document.querySelector(".chart")) {
    hud = document.createElement("div");
    hud.className = "yolo-hud";
    hudIdle = finePointer.matches ? "✥ Press & drag across a chart to hear it" : "✥ Swipe sideways on a chart to hear it";
    hud.innerHTML = `<output>${hudIdle}</output><button type="button" aria-pressed="true">Sound on</button>`;
    document.body.appendChild(hud);
    hudMsg = hud.querySelector("output");
    const mute = hud.querySelector("button");
    mute.addEventListener("click", () => {
      sound.setMuted(!sound.muted);
      mute.setAttribute("aria-pressed", String(!sound.muted));
      mute.textContent = sound.muted ? "Sound off" : "Sound on";
    });
    wireCharts((msg) => { hudMsg.textContent = msg || hudIdle; hud.classList.toggle("live", !!msg); });
  }

  // sections drift up out of the dark as they arrive
  const revealTargets = () => document.querySelectorAll("main > .section, .masthead > *, .hub-card");
  let revealIO = null;
  function arm() {
    if (reduce.matches || !("IntersectionObserver" in window)) return;
    revealIO = new IntersectionObserver((items) => items.forEach((it) => {
      if (!it.isIntersecting) return;
      it.target.classList.add("yolo-in"); revealIO.unobserve(it.target);
      it.target.querySelectorAll(".tile .value, .stat .v").forEach(decode);
    }), { rootMargin: "0px 0px -8% 0px" });
    revealTargets().forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.top < window.innerHeight && r.bottom > 0) { el.classList.add("yolo-in"); return; }  // already on screen
      el.classList.add("yolo-pre"); revealIO.observe(el);
    });
  }
  function disarm() {
    if (revealIO) revealIO.disconnect();
    revealIO = null;
    revealTargets().forEach((el) => el.classList.remove("yolo-pre", "yolo-in"));
  }

  // numbers "decode": random glyphs settle into the real value (text restored exactly)
  const GLYPHS = "0123456789$%×#@*+";
  function decode(el) {
    if (reduce.matches || el.children.length || el.dataset.decoding) return;
    const real = el.textContent;
    if (!real.trim()) return;
    el.dataset.decoding = "1";
    const t0 = performance.now(), dur = 700;
    const tick = (now) => {
      const p = Math.min(1, (now - t0) / dur);
      if (p >= 1 || !isOn()) { el.textContent = real; delete el.dataset.decoding; return; }
      const fixed = Math.floor(p * real.length);
      el.textContent = real.slice(0, fixed) + real.slice(fixed).replace(/[0-9A-Za-z$%×.,]/g,
        () => GLYPHS[Math.floor(Math.random() * GLYPHS.length)]);
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  // glass that catches the light: a glow follows the pointer across cards; small cards tilt toward it
  const TILT = ".tile, .hub-card, .quote, .dcard, .stat";
  let lit = null, tilted = null;
  document.addEventListener("pointermove", (e) => {
    if (!isOn() || !finePointer.matches) return;
    const card = e.target.closest && e.target.closest(".card, .tile, .hub-card");
    if (lit && lit !== card) lit.classList.remove("yolo-lit");
    lit = card;
    if (card) {
      const r = card.getBoundingClientRect();
      card.style.setProperty("--mx", `${e.clientX - r.left}px`);
      card.style.setProperty("--my", `${e.clientY - r.top}px`);
      card.classList.add("yolo-lit");
    }
    if (reduce.matches) return;
    const t = e.target.closest && e.target.closest(TILT);
    if (tilted && tilted !== t) tilted.style.removeProperty("transform");
    tilted = t;
    if (t) {
      const r = t.getBoundingClientRect();
      const rx = ((e.clientY - r.top) / r.height - 0.5) * -7, ry = ((e.clientX - r.left) / r.width - 0.5) * 9;
      t.style.transform = `perspective(700px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg) translateZ(0)`;
    }
  }, { passive: true });

  /* ---------- switching */
  function syncButton() {
    const on = isOn();
    btn.setAttribute("aria-pressed", String(on));
    btn.querySelector(".yolo-label").textContent = on ? "Exit YOLO" : "YOLO";
    btn.title = on ? "Switch to the calmer forest look (Esc)" : "Back to YOLO mode";
  }
  function apply(on) {
    if (on) { root.setAttribute("data-yolo", ""); loadFonts(); }
    else root.removeAttribute("data-yolo");
    store.set(on);
    syncButton();
    if (window.viz && viz.redrawAll) viz.redrawAll();
    document.dispatchEvent(new Event("themechange"));
    if (on) {
      buildTicker(); loom.start(); arm();
      document.querySelectorAll(".tile .value, .stat .v").forEach((el) => {
        const r = el.getBoundingClientRect(); if (r.top < window.innerHeight && r.bottom > 0) decode(el);
      });
    } else {
      loom.stop(); disarm(); sound.close();
      if (tilted) tilted.style.removeProperty("transform");
    }
  }
  function toggle() {
    const next = !isOn();
    const r = btn.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (!document.startViewTransition || reduce.matches) { apply(next); return; }
    // the new world opens as a circle growing out of the button
    const radius = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));
    root.classList.add("yolo-switching");
    const vt = document.startViewTransition(() => apply(next));
    vt.ready.then(() => {
      root.animate({ clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
        { duration: 950, easing: "cubic-bezier(.7, 0, .2, 1)", pseudoElement: "::view-transition-new(root)" });
    }).catch(() => {});
    vt.finished.finally(() => root.classList.remove("yolo-switching"));
  }
  btn.addEventListener("click", toggle);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && isOn() && !e.target.closest("input, select, textarea")) toggle();
  });

  // came back with YOLO already on (the head script set the attribute before first paint)
  if (store.get() || isOn()) apply(true); else syncButton();
})();
