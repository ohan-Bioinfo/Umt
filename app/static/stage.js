"use strict";
/* Sequence stage: one modern hero figure in the Embryo style, shaped as a sea turtle.
   - thousands of fine strands flow inside a turtle silhouette (canvas 2D); flippers sway gently, a bright highlight travels the outline
   - a field of A/C/G/T letters that light up under the pointer (hover reveals a sequence)
   - a card that steps through the analysis stages; hovering head-to-tail along the body picks the stage
   Numbers in the card come from the caller (project snapshot). Letters and strands are decorative.
   Respects reduced motion (static drawing, hover still works); pauses when off-screen or the tab is hidden. */
window.SeqStage = (() => {
  let cur = null;
  const RGB = { A: "95,216,230", C: "111,115,230", G: "211,143,208", T: "176,72,159" };
  const BASES = ["A", "C", "G", "T"];
  const seq = n => { let s = 42; const o = []; for (let i = 0; i < n; i++) { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; o.push(BASES[(s >>> 24) & 3]); } return o; };
  const rnd = (() => { let s = 7; return () => ((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296); })();

  /* ---- turtle silhouette in unit space, facing +x (head right), shell centre at 0,0 ---- */
  const PATH = new Path2D();
  PATH.ellipse(0, 0, 0.62, 0.5, 0, 0, 6.2832);
  PATH.moveTo(0.95, 0); PATH.ellipse(0.86, 0, 0.19, 0.15, 0, 0, 6.2832);
  PATH.moveTo(0.78, 0); PATH.ellipse(0.66, 0, 0.16, 0.2, 0, 0, 6.2832);
  PATH.moveTo(-0.58, 0.05); PATH.lineTo(-0.86, 0.04); PATH.lineTo(-0.86, -0.04); PATH.lineTo(-0.58, -0.05); PATH.closePath();
  [-1, 1].forEach(s => {
    PATH.moveTo(0.3, s * 0.36); PATH.bezierCurveTo(0.42, s * 0.7, 0.66, s * 0.95, 1.0, s * 1.04); PATH.bezierCurveTo(1.0, s * 0.86, 0.82, s * 0.62, 0.6, s * 0.4); PATH.bezierCurveTo(0.5, s * 0.33, 0.4, s * 0.31, 0.3, s * 0.33); PATH.closePath();
    PATH.moveTo(-0.3, s * 0.4); PATH.bezierCurveTo(-0.46, s * 0.6, -0.64, s * 0.72, -0.8, s * 0.7); PATH.bezierCurveTo(-0.76, s * 0.58, -0.64, s * 0.5, -0.46, s * 0.4); PATH.closePath();
  });
  const M = 264, UNIT = 100, HALF = M / 2;
  const mcv = document.createElement("canvas"); mcv.width = mcv.height = M;
  const mctx = mcv.getContext("2d", { willReadFrequently: true });
  mctx.translate(HALF, HALF); mctx.scale(UNIT, UNIT); mctx.fillStyle = "#fff"; mctx.fill(PATH, "nonzero");
  const MASK = mctx.getImageData(0, 0, M, M).data;
  const inside = (u, v) => { const ix = Math.floor(u * UNIT + HALF), iy = Math.floor(v * UNIT + HALF); return ix >= 0 && iy >= 0 && ix < M && iy < M && MASK[(iy * M + ix) * 4 + 3] > 128; };
  const DEPTH = (() => { // chamfer distance to the edge, in mask pixels
    const d = new Float32Array(M * M), INF = 1e4;
    for (let i = 0; i < M * M; i++) d[i] = MASK[i * 4 + 3] > 128 ? INF : 0;
    for (let y = 1; y < M - 1; y++) for (let x = 1; x < M - 1; x++) { const i = y * M + x; if (d[i]) d[i] = Math.min(d[i], d[i - 1] + 1, d[i - M] + 1, d[i - M - 1] + 1.414, d[i - M + 1] + 1.414); }
    for (let y = M - 2; y > 0; y--) for (let x = M - 2; x > 0; x--) { const i = y * M + x; if (d[i]) d[i] = Math.min(d[i], d[i + 1] + 1, d[i + M] + 1, d[i + M + 1] + 1.414, d[i + M - 1] + 1.414); }
    return d;
  })();
  const SHOULDER = { f: [0.34, 0.38], r: [-0.33, 0.4] };
  function limb(u, v) { // which flipper a point belongs to, and how far along it (0 at the shoulder, 1 at the tip)
    const out = (u / 0.62) ** 2 + (v / 0.5) ** 2 > 1.02; const side = v < 0 ? -1 : 1;
    if (out && u > 0.22 && Math.abs(v) > 0.3) { const sh = SHOULDER.f; return { k: "f", side, w: Math.min(1, Math.hypot(u - sh[0], v - side * sh[1]) / 0.85) }; }
    if (out && u < -0.22 && Math.abs(v) > 0.3) { const sh = SHOULDER.r; return { k: "r", side, w: Math.min(1, Math.hypot(u - sh[0], v - side * sh[1]) / 0.5) }; }
    return null;
  }
  const px2u = i => (i - HALF + Math.random() * 0) / UNIT;
  const SCUTES = (() => { const L = []; const hexp = (x, y) => [[x - 0.09, y], [x - 0.045, y - 0.12], [x + 0.045, y - 0.12], [x + 0.09, y], [x + 0.045, y + 0.12], [x - 0.045, y + 0.12]];
    [-0.27, -0.05, 0.17, 0.37].forEach(x => L.push(hexp(x, 0)));
    [[-0.22, 0.34], [0.02, 0.37], [0.27, 0.32]].forEach(([x, y]) => { [-1, 1].forEach(s => L.push([[x - 0.1, s * y], [x, s * (y - 0.07)], [x + 0.1, s * y], [x, s * (y + 0.07)]])); });
    return L; })();

  function stop() { if (cur) { cur.dispose(); cur = null; } }

  function mount(host, stages) {
    stop();
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const bg = host.querySelector("canvas.bg"), fx = host.querySelector("canvas.fx"), card = host.querySelector(".stage-card"), steps = [...host.querySelectorAll(".stage-steps button")];
    const b = bg.getContext("2d"), f = fx.getContext("2d");
    let W = 0, H = 0, DPR = 1, cx = 0, cy = 0, S = 100, TH = 2.93, letters = [], cols = 0, rows = 0, parts = [], rim = [], px = null, py = null, raf = 0, visible = true, stageIdx = 0, pinned = false, lastSwitch = 0, running = false, t0 = performance.now();
    const CELL = 24, RADIUS = 120;

    function build() { // sample particles inside the silhouette (denser towards the shell), plus outline points
      const inner = [], edge = []; for (let iy = 0; iy < M; iy++) for (let ix = 0; ix < M; ix++) { const d = DEPTH[iy * M + ix]; if (d > 0) { (d <= 1.6 ? edge : inner).push(ix, iy, d); } }
      parts = []; const N = 2100;
      while (parts.length < N) {
        const j = Math.floor(rnd() * (inner.length / 3)) * 3, d = inner[j + 2], acc = 0.22 + 0.78 * Math.min(1, d / 26); if (rnd() > acc) continue;
        const u = (inner[j] + rnd() - HALF) / UNIT, v = (inner[j + 1] + rnd() - HALF) / UNIT, l = limb(u, v), depth = Math.min(1, d / 50);
        parts.push({ u, v, l, depth, ax: 0.012 + rnd() * 0.05, ay: 0.012 + rnd() * 0.05, w: 0.0004 + rnd() * 0.0007, ph: rnd() * 6.283, push: 0, x: null, y: null });
      }
      rim = []; const step = Math.max(1, Math.floor(edge.length / 3 / 330));
      for (let j = 0; j < edge.length; j += 3 * step) { const u = (edge[j] + 0.5 - HALF) / UNIT, v = (edge[j + 1] + 0.5 - HALF) / UNIT; rim.push({ u, v, l: limb(u, v), a: Math.atan2(v, u), x: null, y: null }); }
    }
    function size() {
      DPR = Math.min(2, window.devicePixelRatio || 1);
      W = host.clientWidth; H = host.clientHeight; if (!W || !H) return;
      [bg, fx].forEach(c => { c.width = W * DPR; c.height = H * DPR; c.style.width = W + "px"; c.style.height = H + "px"; });
      b.setTransform(DPR, 0, 0, DPR, 0, 0); f.setTransform(DPR, 0, 0, DPR, 0, 0);
      const narrow = W < 520; cx = narrow ? W * 0.5 : W * 0.365; cy = narrow ? H * 0.47 : H * 0.5; S = narrow ? Math.min(W * 0.3, H * 0.215) : Math.min(W * 0.31, H * 0.265); TH = narrow ? 2.6 : 2.93;
      host.style.setProperty("--cx", cx + "px"); host.style.setProperty("--cy", cy + "px");
      cols = Math.ceil(W / CELL) + 1; rows = Math.ceil(H / CELL) + 1; letters = seq(cols * rows);
      parts.forEach(p => { p.x = null; }); rim.forEach(p => { p.x = null; });
      drawLetters(); f.clearRect(0, 0, W, H); if (!running) frame(performance.now(), true);
    }
    const toUnit = (x, y) => { const dx = x - cx, dy = y - cy, c = Math.cos(TH), s = Math.sin(TH); return [(dx * c + dy * s) / S, (-dx * s + dy * c) / S]; };

    function drawLetters() {
      b.clearRect(0, 0, W, H); b.textAlign = "center"; b.textBaseline = "middle";
      for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
        const ch = letters[r * cols + c], x = c * CELL + CELL / 2, y = r * CELL + CELL / 2, [u, v] = toUnit(x, y), inTurtle = inside(u, v);
        let k = 0; if (px !== null) { const d = Math.hypot(x - px, y - py); k = Math.max(0, 1 - d / RADIUS); k = k * k * (3 - 2 * k); }
        const a = (inTurtle ? 0.05 : 0.11) + k * 0.9, size = 11 + k * 7;
        b.font = `400 ${size.toFixed(1)}px "JetBrains Mono",ui-monospace,monospace`; b.fillStyle = `rgba(${k > 0.04 ? RGB[ch] : "154,161,181"},${Math.min(1, a).toFixed(3)})`; b.fillText(ch, x, y);
      }
    }

    function place(p, t, flap) { // unit point -> screen, with flipper sway, bob and a little local flow
      let u = p.u, v = p.v;
      if (p.l) { const sh = SHOULDER[p.l.k], sv = p.l.side * sh[1], ang = flap[p.l.k] * p.l.side * Math.pow(p.l.w, 1.3), c = Math.cos(ang), s = Math.sin(ang), du = u - sh[0], dv = v - sv; u = sh[0] + du * c - dv * s; v = sv + du * s + dv * c; }
      if (p.ax) { u += Math.cos(t * p.w + p.ph) * p.ax; v += Math.sin(t * p.w * 1.3 + p.ph) * p.ay; }
      const th = TH + flap.yaw, c = Math.cos(th), s = Math.sin(th);
      return [cx + flap.dx + S * (u * c - v * s), cy + flap.dy + S * (u * s + v * c)];
    }

    function frame(t, once) {
      const tt = once || reduced ? 0 : t - t0, flap = { f: Math.sin(tt * 0.0011) * 0.2, r: Math.sin(tt * 0.0011 - 0.9) * 0.14, yaw: Math.sin(tt * 0.00045) * 0.035, dx: Math.sin(tt * 0.00031) * S * 0.03, dy: Math.cos(tt * 0.00042) * S * 0.025 };
      f.globalCompositeOperation = "destination-out"; f.fillStyle = `rgba(0,0,0,${once ? 1 : 0.13})`; f.fillRect(0, 0, W, H); f.globalCompositeOperation = "lighter"; f.lineCap = "round";
      for (const p of parts) {
        let [x, y] = place(p, tt, flap), glow = 0;
        if (px !== null) { const dx = x - px, dy = y - py, d = Math.hypot(dx, dy); if (d < 90) { glow = 1 - d / 90; p.push += (glow * 6 - p.push) * 0.08; const n = d || 1; x += dx / n * p.push; y += dy / n * p.push; } else p.push *= 0.93; } else p.push *= 0.93;
        const dp = p.depth, col = !p.l && p.u > 0.62 ? "236,170,226" : p.l ? (p.l.w > 0.6 ? "150,160,250" : "111,115,230") : dp > 0.62 ? "95,216,230" : dp > 0.3 ? "190,205,240" : "211,143,208";
        f.strokeStyle = `rgba(${col},${(0.3 + glow * 0.6).toFixed(2)})`; f.lineWidth = 1;
        f.beginPath(); f.moveTo(p.x ?? x, p.y ?? y); f.lineTo(x + 0.01, y); f.stroke(); p.x = x; p.y = y;
      }
      f.lineWidth = 1; f.strokeStyle = "rgba(255,255,255,0.10)"; // shell plates: quiet and static on the shell
      { const c = Math.cos(TH + flap.yaw), s = Math.sin(TH + flap.yaw); for (const poly of SCUTES) { f.beginPath(); poly.forEach(([u, v], i) => { const X = cx + flap.dx + S * (u * c - v * s), Y = cy + flap.dy + S * (u * s + v * c); i ? f.lineTo(X, Y) : f.moveTo(X, Y); }); f.closePath(); f.stroke(); } }
      const sweep = (tt * 0.0013) % 6.283; // bright highlight travelling round the outline
      for (const p of rim) {
        const [x, y] = place({ u: p.u, v: p.v, l: p.l }, tt, flap); let da = Math.abs(((p.a - sweep + 9.425) % 6.283) - 3.1416); da = 3.1416 - da; const k = Math.max(0, 1 - da / 0.7);
        f.fillStyle = `rgba(${k > 0.2 ? "207,224,255" : "127,155,255"},${(0.26 + k * 0.6).toFixed(2)})`; f.beginPath(); f.arc(x, y, 0.7 + k * 0.85, 0, 6.283); f.fill();
      }
      f.globalCompositeOperation = "source-over";
    }

    function loop(t) { raf = 0; if (!running) return; frame(t); raf = requestAnimationFrame(loop); }
    function start() { if (reduced || running || !visible || document.hidden) return; running = true; raf = requestAnimationFrame(loop); }
    function pause() { running = false; if (raf) cancelAnimationFrame(raf); raf = 0; }

    function setStage(i, pin) {
      stageIdx = (i + stages.length) % stages.length; if (pin !== undefined) pinned = pin;
      const s = stages[stageIdx];
      card.innerHTML = ""; const mk = (tag, cls, txt) => { const e = document.createElement(tag); e.className = cls; e.textContent = txt; card.appendChild(e); };
      mk("span", "label", `Stage ${String(stageIdx + 1).padStart(2, "0")} / ${String(stages.length).padStart(2, "0")}`); mk("b", "sc-title", s.title); mk("span", "sc-body", s.body);
      steps.forEach((bt, j) => { bt.classList.toggle("on", j === stageIdx); bt.classList.toggle("done", j < stageIdx); bt.setAttribute("aria-pressed", String(j === stageIdx)); });
      host.querySelector(".stage-progress").style.setProperty("--p", (stageIdx / (stages.length - 1)) * 100 + "%");
      lastSwitch = performance.now();
    }

    const rel = e => { const r = host.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    let drawQueued = false; const queueLetters = () => { if (!drawQueued) { drawQueued = true; requestAnimationFrame(() => { drawQueued = false; drawLetters(); if (!running) frame(performance.now(), true); }); } };
    const zoneOf = u => (u > 0.5 ? 0 : u > 0.05 ? 1 : u > -0.4 ? 2 : 3); // head to tail: Reads, Alignment, Variants, Insight
    const onMove = e => {
      [px, py] = rel(e); queueLetters();
      const [u, v] = toUnit(px, py);
      if (inside(u, v) && e.pointerType !== "touch") { const i = zoneOf(u); if (i !== stageIdx || !pinned) setStage(i, true); host.classList.add("hot"); }
      else { host.classList.remove("hot"); }
    };
    const onLeave = () => { px = py = null; pinned = false; host.classList.remove("hot"); queueLetters(); };
    host.addEventListener("pointermove", onMove); host.addEventListener("pointerleave", onLeave);
    steps.forEach((bt, j) => bt.addEventListener("click", () => setStage(j, true)));
    const timer = setInterval(() => { if (!pinned && !reduced && visible && !document.hidden && performance.now() - lastSwitch > 4200) setStage(stageIdx + 1); }, 600);
    const io = new IntersectionObserver(es => { visible = es[0].isIntersecting; visible ? start() : pause(); }); io.observe(host);
    const ro = new ResizeObserver(size); ro.observe(host);
    const onVis = () => (document.hidden ? pause() : start()); document.addEventListener("visibilitychange", onVis);

    build(); size(); setStage(0, false); start();
    cur = { dispose() { pause(); clearInterval(timer); io.disconnect(); ro.disconnect(); document.removeEventListener("visibilitychange", onVis); host.removeEventListener("pointermove", onMove); host.removeEventListener("pointerleave", onLeave); },
      state: () => ({ running, stage: stageIdx, visible, reduced, geom: { cx, cy, S, th: TH }, particles: parts.length }) };
    return cur;
  }
  return { mount, stop, state: () => (cur ? cur.state() : null), inside };
})();
