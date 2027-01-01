"use strict";
/* Sequence stage: one modern hero figure in the Embryo style.
   - a flowing particle orb (canvas 2D)
   - a field of A/C/G/T letters that light up under the pointer (hover reveals a sequence)
   - a card that steps through the analysis stages; numbers come from the caller (project snapshot)
   Decorative letters and particles are illustrative, not data. Respects reduced motion, pauses when off-screen or tab hidden. */
window.SeqStage = (() => {
  let cur = null;
  const RGB = { A: "95,216,230", C: "111,115,230", G: "211,143,208", T: "176,72,159" };
  const BASES = ["A", "C", "G", "T"];
  const seq = n => { let s = 42; const o = []; for (let i = 0; i < n; i++) { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; o.push(BASES[(s >>> 24) & 3]); } return o; };
  const rnd = (() => { let s = 7; return () => ((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296); })();

  function stop() { if (cur) { cur.dispose(); cur = null; } }

  function mount(host, stages, opts = {}) {
    stop();
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const bg = host.querySelector("canvas.bg"), fx = host.querySelector("canvas.fx"), card = host.querySelector(".stage-card"), steps = [...host.querySelectorAll(".stage-steps button")];
    const b = bg.getContext("2d"), f = fx.getContext("2d");
    let W = 0, H = 0, DPR = 1, cx = 0, cy = 0, R = 0, letters = [], cols = 0, rows = 0, parts = [], px = null, py = null, raf = 0, visible = true, stageIdx = 0, pinned = false, lastSwitch = 0, running = false, t0 = performance.now();
    const CELL = 24, RADIUS = 120;

    function size() {
      DPR = Math.min(2, window.devicePixelRatio || 1);
      W = host.clientWidth; H = host.clientHeight; if (!W || !H) return;
      [bg, fx].forEach(c => { c.width = W * DPR; c.height = H * DPR; c.style.width = W + "px"; c.style.height = H + "px"; });
      b.setTransform(DPR, 0, 0, DPR, 0, 0); f.setTransform(DPR, 0, 0, DPR, 0, 0);
      const narrow = W < 520; cx = narrow ? W * 0.5 : W * 0.4; cy = narrow ? H * 0.5 : H * 0.47; R = narrow ? Math.min(W * 0.34, H * 0.25) : Math.min(W * 0.32, H * 0.32);
      host.style.setProperty('--cx', cx + 'px'); host.style.setProperty('--cy', cy + 'px'); host.style.setProperty('--d', (2 * R * 1.0625) + 'px');
      cols = Math.ceil(W / CELL) + 1; rows = Math.ceil(H / CELL) + 1; letters = seq(cols * rows);
      const n = Math.min(2100, Math.round(W * H / 125));
      parts = Array.from({ length: n }, () => { const r0 = R * (0.1 + 0.9 * Math.sqrt(rnd())); return { r0, th: rnd() * 6.283, w: (0.00042 + rnd() * 0.00055) * (1.45 - r0 / R), wob: 2 + rnd() * 7, ph: rnd() * 6.283, push: 0, x: cx, y: cy, band: r0 / R }; });
      drawLetters(); f.clearRect(0, 0, W, H); if (!running) frame(performance.now(), true);
    }

    function drawLetters() {
      b.clearRect(0, 0, W, H); b.textAlign = "center"; b.textBaseline = "middle";
      for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
        const ch = letters[r * cols + c], x = c * CELL + CELL / 2, y = r * CELL + CELL / 2;
        const dc = Math.hypot(x - cx, y - cy), inOrb = dc < R * 1.08;
        let k = 0; if (px !== null) { const d = Math.hypot(x - px, y - py); k = Math.max(0, 1 - d / RADIUS); k = k * k * (3 - 2 * k); }
        const a = (inOrb ? 0.05 : 0.11) + k * 0.9, size = 11 + k * 7;
        b.font = `400 ${size.toFixed(1)}px "JetBrains Mono",ui-monospace,monospace`; b.fillStyle = `rgba(${k > 0.04 ? RGB[ch] : "154,161,181"},${Math.min(1, a).toFixed(3)})`; b.fillText(ch, x, y);
      }
    }

    function frame(t, once) {
      const dt = t - t0; f.globalCompositeOperation = "destination-out"; f.fillStyle = `rgba(0,0,0,${once ? 1 : 0.11})`; f.fillRect(0, 0, W, H); f.globalCompositeOperation = "lighter"; f.lineCap = "round";
      for (const p of parts) {
        if (!once && !reduced) p.th += p.w * 16.7;
        const rr = p.r0 + Math.sin(dt * 0.0006 + p.ph) * p.wob + p.push;
        let x = cx + Math.cos(p.th) * rr, y = cy + Math.sin(p.th) * rr * 0.985, glow = 0;
        if (px !== null) { const dx = x - px, dy = y - py, d = Math.hypot(dx, dy); if (d < 90) { glow = 1 - d / 90; p.push += (glow * 5 - p.push) * 0.08; } else p.push *= 0.93; } else p.push *= 0.93;
        const band = p.band, col = band > 0.86 ? "180,215,255" : band > 0.5 ? "95,216,230" : band > 0.24 ? "190,200,235" : "211,143,208";
        f.strokeStyle = `rgba(${col},${(0.3 + glow * 0.6).toFixed(2)})`; f.lineWidth = band > 0.86 ? 1.3 : 1;
        f.beginPath(); f.moveTo(p.x, p.y); f.lineTo(x, y); f.stroke(); p.x = x; p.y = y;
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
    const onMove = e => {
      [px, py] = rel(e); queueLetters();
      const d = Math.hypot(px - cx, py - cy);
      if (d < R * 1.08 && e.pointerType !== "touch") { const ang = (Math.atan2(py - cy, px - cx) + Math.PI / 2 + 6.283) % 6.283; const i = Math.floor(ang / 6.283 * stages.length); if (i !== stageIdx || !pinned) setStage(i, true); host.classList.add("hot"); }
      else { host.classList.remove("hot"); }
    };
    const onLeave = () => { px = py = null; pinned = false; host.classList.remove("hot"); queueLetters(); };
    host.addEventListener("pointermove", onMove); host.addEventListener("pointerleave", onLeave);
    steps.forEach((bt, j) => bt.addEventListener("click", () => setStage(j, true)));
    const timer = setInterval(() => { if (!pinned && !reduced && visible && !document.hidden && performance.now() - lastSwitch > 4200) setStage(stageIdx + 1); }, 600);
    const io = new IntersectionObserver(es => { visible = es[0].isIntersecting; visible ? start() : pause(); }); io.observe(host);
    const ro = new ResizeObserver(size); ro.observe(host);
    const onVis = () => (document.hidden ? pause() : start()); document.addEventListener("visibilitychange", onVis);

    size(); setStage(0, false); start();
    cur = { dispose() { pause(); clearInterval(timer); io.disconnect(); ro.disconnect(); document.removeEventListener("visibilitychange", onVis); host.removeEventListener("pointermove", onMove); host.removeEventListener("pointerleave", onLeave); }, state: () => ({ running, stage: stageIdx, visible, reduced }) };
    return cur;
  }
  return { mount, stop, state: () => (cur ? cur.state() : null) };
})();
