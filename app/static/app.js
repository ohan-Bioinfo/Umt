"use strict";
/* UMT Sea Turtle Genomics Hub: single-page app. All interpolated values are HTML-escaped by html``. */
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
class Raw { constructor(s) { this.s = s; } }
const fmt = v => v instanceof Raw ? v.s : Array.isArray(v) ? v.map(fmt).join("") : esc(v);
const html = (strs, ...vals) => new Raw(strs.reduce((a, s, i) => a + s + (i < vals.length ? fmt(vals[i]) : ""), ""));
const $ = (s, r = document) => r.querySelector(s);
const view = $("#view");
const show = (el, r) => { el.innerHTML = r.s; };
const debounce = (f, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => f(...a), ms); }; };

async function api(path, body, headers = {}) {
  const opt = body === undefined ? { headers } : { method: "POST", headers: { "Content-Type": "application/json", ...headers }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) {
    let d = j.detail;
    if (Array.isArray(d)) d = d.map(x => (x.msg || "").replace("Value error, ", "") + (x.loc ? ` (${x.loc.slice(-1)[0]})` : "")).join("; ");
    const e = new Error(d || `Error ${r.status}`); e.status = r.status; throw e;
  }
  return j;
}
const md = t => { // tiny, escape-first markdown: **bold** and "- " lists
  const lines = esc(t).split("\n"); let out = "", ul = false;
  for (const l of lines) {
    const b = l.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
    if (l.startsWith("- ")) { if (!ul) { out += "<ul>"; ul = true; } out += `<li>${b.slice(2)}</li>`; }
    else { if (ul) { out += "</ul>"; ul = false; } out += b ? `<p style="margin:4px 0">${b}</p>` : ""; }
  }
  return new Raw(out + (ul ? "</ul>" : ""));
};
const stat = s => html`<span class="st ${s}">${String(s).replace("_", " ")}</span>`;
const skeleton = () => show(view, html`<div class="card"><div class="skel" style="width:40%"></div><br><div class="skel"></div><br><div class="skel" style="width:70%"></div></div>`);
const num = (v, d = 1) => (v ?? "") === "" ? "" : Number(v).toFixed(d);
const range = a => a[0] === a[1] ? `${a[0]}` : `${a[0]}–${a[1]}`;

/* ---------- AI drawer ---------- */
const drawer = $("#drawer"), msgs = $("#msgs");
const openDrawer = () => { drawer.classList.add("open"); $("#fab").style.display = "none"; $("#drawerQ").focus(); };
const closeDrawer = () => { drawer.classList.remove("open"); $("#fab").style.display = ""; };
function addMsg(cls, content) { const d = document.createElement("div"); d.className = "msg " + cls; d.innerHTML = content.s; msgs.appendChild(d); msgs.scrollTop = msgs.scrollHeight; return d; }
async function ask(q) {
  openDrawer(); addMsg("u", html`${q}`);
  const wait = addMsg("a", html`<div class="skel" style="width:160px"></div>`);
  try {
    const r = await api("/api/ask", { q });
    const cites = r.citations.length ? html`<span class="cite">Sources: ${r.citations.map(c => html`[${c.n}] ${c.title.slice(0, 48)} (${c.source.slice(0, 40)}) · `)}</span>` : html``;
    wait.innerHTML = html`${md(r.answer)}${cites}<span class="cite">${r.mode === "llm" ? "AI-written from hub data" : r.mode === "extract" ? "Retrieved from hub data, no guesswork" : ""}</span>`.s;
  } catch (e) { wait.innerHTML = html`<span class="err">${e.message}</span>`.s; }
  msgs.scrollTop = msgs.scrollHeight;
}
$("#drawerForm").addEventListener("submit", e => { e.preventDefault(); const i = $("#drawerQ"); const q = i.value.trim(); if (q.length >= 2) { i.value = ""; ask(q); } });
$("#fab").onclick = $("#askBtn").onclick = openDrawer; $("#closeDrawer").onclick = closeDrawer;
addEventListener("keydown", e => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openDrawer(); } if (e.key === "Escape") closeDrawer(); });
const setTheme = t => { document.documentElement.dataset.theme = t; localStorage.setItem("umt-theme", t); };
setTheme(localStorage.getItem("umt-theme") || "light");
$("#themeBtn").onclick = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");


const ICO = {
  dna: '<path d="M8 3c0 4 8 5 8 9s-8 5-8 9M16 3c0 4-8 5-8 9s8 5 8 9M9 6h6M9 18h6M8 12h8"/>',
  db: '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6"/>',
  doc: '<path d="M7 3h7l4 4v14H7zM14 3v4h4M10 12h5M10 16h5"/>',
  news: '<path d="M5 5h11v14H7a2 2 0 0 1-2-2zM16 9h3v8a2 2 0 0 1-2 2M8 9h5M8 13h5"/>',
  map: '<path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2zM9 4v14M15 6v14"/>',
  coin: '<circle cx="12" cy="12" r="8"/><path d="M14.500 9.500c-.5-1-1.500-1.500-2.500-1.500-1.400 0-2.500.8-2.500 2s1 1.700 2.500 2 2.500.8 2.500 2-1.100 2-2.500 2c-1 0-2-.5-2.500-1.500M12 6v2M12 16v2"/>',
  pulse: '<path d="M3 12h4l2-6 4 12 2-6h6"/>',
  up: '<path d="M12 16V4M7 9l5-5 5 5M5 20h14"/>',
};
const ico = n => new Raw(`<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">${ICO[n]}</svg>`);
const stepCls = st => st === "done" ? "done" : st === "running" ? "running" : "pending";
const stepper = pipe => {
  const last = pipe.reduce((a, p, i) => p.state === "done" ? i : a, -1);
  return html`<div class="stepper" role="list"><span class="fillbar" style="width:${84 * Math.max(0, last) / Math.max(1, pipe.length - 1)}%"></span>
    ${pipe.map(p => html`<div class="stp ${stepCls(p.state)}" role="listitem"><i></i><b>${p.step}</b><em>${p.state}</em></div>`)}</div>`;
};
const GROUPS = [["wild", "Wild", "var(--g-wild)"], ["captive_healthy", "Captive, healthy", "var(--g-healthy)"], ["captive_unhealthy", "Captive, unhealthy", "var(--g-unhealthy)"]];
const frohPlot = samples => { // dot plot: F-ROH (%) by sample, grouped, direct-labelled; zero-based axis
  const W = 560, H = 312, L = 150, R = 30, T = 24, max = 8, x = v => L + v / max * (W - L - R);
  const grid = [0, 2, 4, 6, 8].map(v => html`<line x1="${x(v)}" x2="${x(v)}" y1="${T}" y2="${H - 40}" stroke="var(--line)"/><text x="${x(v)}" y="${H - 26}" text-anchor="middle" class="ax">${v}</text>`);
  const rows = GROUPS.map(([g, label, c], gi) => { const y = T + 40 + gi * 62, ss = samples.filter(s => s.grp === g);
    return html`<text x="${L - 16}" y="${y + 4}" text-anchor="end" class="rl">${label}</text><line x1="${L}" x2="${W - R}" y1="${y}" y2="${y}" stroke="var(--line-strong)" stroke-dasharray="2 5"/>
      ${ss.map((s, i) => html`<circle cx="${x(s.froh_pct)}" cy="${y}" r="9" fill="${c}"/><text x="${x(s.froh_pct)}" y="${y + (i % 2 ? 28 : -16)}" text-anchor="middle" class="ax">${s.sample} ${s.froh_pct.toFixed(1)}</text>`)}`; });
  return html`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Dot plot of inbreeding F-ROH in percent for six genomes: wild ${samples.filter(s => s.grp === "wild").map(s => s.froh_pct).join(" and ")}, captive higher." class="fp">${grid}${rows}<text x="${(L + W - R) / 2}" y="${H - 6}" text-anchor="middle" class="ax">F-ROH (% of genome)</text></svg>`;
};

const stageDefs = h => [
  { key: "Reads", title: `${h.genomes} libraries, ${h.read_text}`, body: `Sequenced on the ${h.instrument}.` },
  { key: "Alignment", title: `${range(h.depth_dedup)}x mean depth`, body: "Per genome, duplicates removed." },
  { key: "Variants", title: `${range(h.snps_M)} million SNPs`, body: "Called by both variant callers." },
  { key: "Insight", title: `F-ROH ${range(h.froh_wild)} % wild, ${range(h.froh_captive)} % captive`, body: "Share of the genome in runs of homozygosity." }];

/* ---------- views ---------- */
const V = {};
V[""] = async () => {
  const [o, S, M, G] = await Promise.all([api("/api/overview"), api("/api/samples"), fetch("/static/my_map.json").then(r => r.json()), api("/api/map")]), h = o.headline, mk = mapKit(M, G);
  const stats = [[`${h.genomes}`, "whole genomes sequenced"], [`${range(h.depth_dedup)}x`, "depth per genome"], [`${range(h.het_pct)} %`, "genome-wide heterozygosity"], [`${h.unrelated_pairs[0]} of ${h.unrelated_pairs[1]}`, "sample pairs unrelated"]];
  const ex = ["How inbred are wild versus captive turtles?", "Where can I download the reads?", "Which public BioProjects are from Malaysia?", "Which grants fit sea turtle work?"];
  const svc = [["01", "dna", "Request an analysis", `Choose from ${o.counts.analyses} bioinformatics analyses. The AI checks your request before a reviewer sees it.`, "#/analysis"],
    ["02", "db", "Retrieve data", `${o.counts.samples} genomes, public ENA accessions and key results, each with its source file. Export as CSV.`, "#/data"],
    ["03", "doc", "Submit a proposal", "Get an instant completeness score, related hub data and funders that may fit.", "#/proposals"]];
  const more = [["up", "Submit data", "Register a sample you hold. Metadata only; a reviewer approves it first.", "#/submit"], ["news", "Research news", "Sea turtle papers and headlines, global and Malaysia.", "#/news"],
    ["map", "Malaysia map", "Where the genomes were collected, and related localities.", "#/map"], ["coin", "Grants", "Funders whose own pages we checked.", "#/grants"], ["pulse", "Ongoing research", "Project status and analyses in progress.", "#/ongoing"]];
  show(view, html`
  <section class="hero2"><div>
      <span class="eyebrow">SEATRU · Universiti Malaysia Terengganu</span>
      <h1><span>Sea turtle genomics,</span><span class="gradtext">ready to ask.</span></h1>
      <p class="sub">${h.genomes} adult female green turtles sequenced on the ${h.instrument}, ${h.read_text}. Analysis support, data and research updates for students.</p>
      <div class="cta"><a class="btn grad" href="#/analysis">Request an analysis <span class="arr" aria-hidden="true">↗</span></a><a class="btn alt" href="#/data">Explore the data</a></div>
    </div>
    <figure class="stage" id="stage" style="margin:0" aria-label="Animated sea turtle made of sequence strands. Decorative. Use the stage buttons, or hover along the turtle from head to tail, to read the project numbers.">
      <canvas class="bg" aria-hidden="true"></canvas><canvas class="fx" aria-hidden="true"></canvas>
      <div class="stage-card" aria-live="polite"></div>
      <div class="stage-steps" role="group" aria-label="Analysis stages"><div class="stage-progress"></div>${stageDefs(h).map((sd, i) => html`<button type="button" aria-pressed="false"><i></i><span>${sd.key}</span></button>`)}</div>
      <span class="stage-hint label">Hover the turtle, head to tail</span>
      <figcaption class="stage-cap">Illustrative figure. The turtle, letters and strands are decorative. Numbers in the card come from the project snapshot of ${o.generated.slice(0, 10)}.</figcaption></figure>
  </section>
  <section class="band askband"><div><span class="eyebrow">Ask the Hub</span><h2 style="font-size:2rem;line-height:1.1;margin:14px 0 8px">Answers from your data, with sources.</h2><p class="note" style="margin:0">Unknown questions get "not in the hub data", never a guess.</p></div>
    <div><form class="askbox" id="heroAsk"><input id="heroQ" maxlength="300" placeholder="Ask about genomes, analyses, grants, the map…" aria-label="Ask the Hub" autocomplete="off"><button class="btn">Ask</button></form>
    <div class="sugg">${ex.map(q => html`<button type="button" data-q="${q}">${q}</button>`)}</div></div></section>
  <section class="stats">${stats.map(([b, s]) => html`<div class="stat"><b>${b}</b><span>${s}</span></div>`)}</section>
  <section class="band resultband"><div><span class="eyebrow">Result</span><h2 style="font-size:clamp(1.6rem,3vw,2.4rem);line-height:1.1;margin:14px 0 12px">Captive turtles carry more of their genome in runs of homozygosity.</h2>
      <p class="note" style="font-size:15px">F-ROH is the share of the genome in long stretches where both copies are identical, a marker of inbreeding. Wild ${range(h.froh_wild)} %, captive ${range(h.froh_captive)} %. This is ${S.items.filter(x => x.grp === "wild").length} wild and ${S.items.filter(x => x.grp !== "wild").length} captive genomes: a small sample, not a population estimate.</p></div>
    <figure class="card fig" style="margin:0"><div class="head"><span class="label">Inbreeding by genome</span></div><div class="legend">${GROUPS.map(([g, l, c]) => html`<span><i style="background:${c}"></i>${l}</span>`)}</div><div class="plot">${frohPlot(S.items)}</div>
      <figcaption class="cap">F-ROH, % of genome · n = ${S.items.length} genomes · Source: Iter-1 analysis on rack, snapshot ${o.generated.slice(0, 10)}</figcaption></figure></section>
  <section class="mapband"><div class="sec-head" style="margin:0 0 22px"><div><span class="label">Malaysia map</span><h2>From Pulau Redang to Rantau Abang.</h2></div><span class="spacer"></span></div>
    <p class="note" style="font-size:15px;max-width:720px;margin:-6px 0 22px">The wild genomes come from the Chagar Hutang nesting site on Pulau Redang, the captive ones from the Turtle Conservation and Information Centre at Rantau Abang, both in Terengganu. Each place lists the public SRA and BioProject records tied to it. Positions are rounded to about 10 km to protect nesting sites.</p>${mapBlock(mk, true)}</section>
  <div class="sec-head"><div><span class="label">What you can do</span><h2>Three ways we help.</h2></div></div>
  <div class="grid g3">${svc.map(([i, ic, t, d, hr]) => html`<a class="card svc" href="${hr}"><div><div class="row" style="justify-content:space-between"><span class="idx">${i}</span>${ico(ic)}</div><h3>${t}</h3><p>${d}</p></div><span class="go">Open <span aria-hidden="true">↗</span></span></a>`)}</div>
  <div class="sec-head"><div><span class="label">Explore the research</span><h2>Around the project.</h2></div><span class="spacer"></span>${waBtn("Chat with SEATRU", "Hello SEATRU, I have a question about the Genomics Hub.")}</div>
  <nav class="rows" aria-label="Research sections">${more.map(([ic, t, d, hr]) => html`<a href="${hr}">${ico(ic)}<div><b>${t}</b><small>${d}</small></div><span class="go" aria-hidden="true">→</span></a>`)}</nav>
  <section class="band"><div class="row" style="margin-bottom:22px"><div><span class="label">Project progress</span><h2 style="font-size:1.75rem;margin-top:8px">Green turtle genomes</h2></div><span class="spacer"></span><a class="btn alt sm" href="#/ongoing">Full status</a></div>${stepper(o.pipeline)}
    <p class="note" style="margin:26px 0 0">Species in the hub: ${o.species.map(x => x.name + " (" + x.latin + ", " + x.genomes + " genomes, " + x.bioproject + ")").join("; ")}. More species can be added by the department.</p></section>`);
  SeqStage.mount($("#stage"), stageDefs(h)); wireMap(mk);
  $("#heroAsk").onsubmit = e => { e.preventDefault(); const q = $("#heroQ").value.trim(); if (q.length >= 2) { $("#heroQ").value = ""; ask(q); } };
  view.querySelectorAll(".sugg button").forEach(b => b.onclick = () => ask(b.dataset.q));
  $("#foot").textContent = `Built from the rack analysis snapshot of ${o.generated.replace("T", " ")}. Prototype. Research data only; not for clinical or veterinary diagnosis. Raw reads: ENA ${o.species[0].bioproject}.`;
};

V.analysis = async () => {
  const A = await api("/api/analyses");
  let filter = "";
  const catalog = () => html`${A.items.filter(a => !filter || a.data_types.includes(filter)).map(a => html`
    <div class="card acard"><h4>${a.name}</h4><p>${a.description}</p>
      <div class="meta"><b>Data:</b> ${a.data_types.map(d => html`<span class="pill">${d}</span>`)}</div>
      <div class="meta"><b>Needs:</b> ${a.inputs}</div><div class="meta"><b>You get:</b> ${a.output}</div>
      <button class="btn alt sm" data-pick="${a.key}">Request this</button></div>`)}`;
  show(view, html`<h2 class="page">Bioinformatics analysis</h2>
  <p class="lead">Choose an analysis, describe your project, and the AI assistant tells you what is missing before you submit. A reviewer approves each request, and the Embryo team runs the pipelines only after a separate approval. Nothing runs automatically.</p><p>${waBtn("Ask SEATRU about analyses", "Hello SEATRU, I would like advice on a bioinformatics analysis.")}</p>
  <div class="tabs" id="dtf"><button class="on" data-f="">All data types</button>${A.data_types.filter(d => d !== "Other").map(d => html`<button data-f="${d}">${d}</button>`)}</div>
  <div class="grid g3" id="cat"></div>
  <div class="grid g2" style="margin-top:22px" id="reqArea">
    <div class="card"><h3>Request an analysis</h3>
      <form class="f" id="rf">
        <label>Name<input name="name" required minlength="2" maxlength="80" autocomplete="name"></label>
        <label>UMT email<input name="email" type="email" required placeholder="name@umt.edu.my" autocomplete="email"></label>
        <label>Supervisor<input name="supervisor" maxlength="80"></label>
        <label>Species<select name="species"><option>Green turtle (Chelonia mydas)</option><option>Other species</option></select></label>
        <label>Data type<select name="data_type">${A.data_types.map(d => html`<option>${d}</option>`)}</select></label>
        <label>Analysis<select name="analysis"><option value="advise">Not sure, advise me</option>${A.items.map(a => html`<option value="${a.key}">${a.name}</option>`)}</select></label>
        <label class="full">Project summary<textarea name="summary" rows="5" required minlength="10" maxlength="2000" placeholder="Aim, number of samples, where the data is, permit or ethics reference"></textarea></label>
        <div class="full row"><button class="btn" id="rsub">Submit request</button><span class="note" id="rmsg">Prototype: use test details only. Requests are reviewed before any work starts.</span></div>
      </form></div>
    <div class="ai" id="triage"><h4>AI assistant</h4><p class="note">Start describing your project. I will suggest an analysis and list anything a reviewer will ask for.</p></div>
  </div>`);
  const fill = () => show($("#cat"), catalog());
  fill();
  $("#cat").onclick = e => { const k = e.target.dataset.pick; if (k) { $("#rf [name=analysis]").value = k; live(); $("#reqArea").scrollIntoView({ behavior: "smooth" }); $("#rf [name=summary]").focus(); } };
  $("#dtf").onclick = e => { if (e.target.tagName !== "BUTTON") return; filter = e.target.dataset.f; $("#dtf .on").classList.remove("on"); e.target.classList.add("on"); fill(); };
  const f = $("#rf");
  const live = debounce(async () => {
    const d = Object.fromEntries(new FormData(f)); if ((d.summary || "").length < 10) return;
    try { const t = await api("/api/requests/triage", { data_type: d.data_type, analysis: d.analysis, summary: d.summary, supervisor: d.supervisor }); show($("#triage"), triageView(t)); } catch (e) { /* ignore */ }
  }, 600);
  f.addEventListener("input", live); f.addEventListener("change", live);
  const pickSug = e => { const k = e.target.dataset.sug; if (k) { f.analysis.value = k; live(); } };
  $("#triage").onclick = pickSug;
  f.onsubmit = async e => {
    e.preventDefault(); $("#rsub").disabled = true;
    try {
      const r = await api("/api/requests", Object.fromEntries(new FormData(f)));
      show($("#reqArea"), html`<div class="card" style="grid-column:1/-1"><h3>Request received</h3><p>Your reference is <b style="font-size:20px">${r.ref}</b>. Keep it with your email to track progress.</p><p class="note">${r.message}</p><a class="btn alt sm" href="#/track">Track a request</a></div>`);
    } catch (err) { $("#rmsg").innerHTML = html`<span class="err">${err.message}</span>`.s; $("#rsub").disabled = false; }
  };
};
function triageView(t) {
  return html`<h4>AI assistant</h4>
  ${t.flags.length ? html`<p class="warn"><b>Please check:</b></p><ul>${t.flags.map(x => html`<li class="warn">${x}</li>`)}</ul>` : ""}
  ${t.warnings.length ? html`<ul>${t.warnings.map(x => html`<li class="warn">${x}</li>`)}</ul>` : ""}
  <p style="margin:8px 0 4px"><b>Suggested analysis</b> <span class="note">(click to select)</span></p>
  ${t.suggested.map(s => html`<span class="pill btnlike" data-sug="${s.key}" title="${s.why}">${s.name}</span>`)}
  <p style="margin:12px 0 2px"><b>${t.missing.length ? "A reviewer will ask for" : "Looks complete"}</b></p>
  ${t.missing.length ? html`<ul>${t.missing.map(m => html`<li>${m}</li>`)}</ul>` : html`<p class="ok">Nothing obvious is missing.</p>`}
  <p class="note" style="margin-top:10px">Suggestions come from the hub's analysis catalogue and simple checks on your text. They are advice, not approval.</p>`;
}

V.data = async () => {
  const [S, D, F, L, SB, PB] = await Promise.all([api("/api/samples"), api("/api/datasets"), api("/api/facts"), api("/api/literature"), api("/api/submissions/approved"), api("/api/public")]);
  let tab = ["genomes", "datasets", "public", "results", "subs", "lit"].includes(location.hash.split("/")[2]) ? location.hash.split("/")[2] : "genomes", q = "", grp = "", pscope = "malaysia";
  const fmax = Math.max(...S.items.map(s => s.froh_pct)), hmax = Math.max(...S.items.map(s => s.het_pct));
  const col = { wild: "var(--g-wild)", captive_healthy: "var(--g-healthy)", captive_unhealthy: "var(--g-unhealthy)" };
  const bar = (v, m, c) => html`<div class="row" style="gap:8px"><div class="bar2" style="flex:1"><i style="width:${100 * v / m}%;background:${c}"></i></div><span>${v}</span></div>`;
  const vals = v => { try { const x = JSON.parse(v); return Array.isArray(x) ? x.join(", ") : String(x); } catch { return v; } };
  const body = () => {
    if (tab === "genomes") {
      const rows = S.items.filter(s => (!grp || s.grp === grp) && (!q || JSON.stringify(s).toLowerCase().includes(q)));
      return html`<div class="row" style="margin-bottom:12px"><input id="sq" placeholder="Search samples…" value="${q}" style="max-width:260px"><select id="sg" style="max-width:220px"><option value="">All groups</option>${S.groups.map(g => html`<option ${g === grp ? "selected" : ""}>${g}</option>`)}</select><span class="spacer"></span><a class="btn alt sm" href="/api/export/samples.csv">⬇ CSV</a></div>
      <div class="legend" style="padding:0 0 12px">${GROUPS.map(([g, l, c]) => html`<span><i style="background:${c}"></i>${l}</span>`)}</div><table><thead><tr><th>Sample</th><th>Group</th><th class="n">Depth (x)</th><th>Het. (%)</th><th>F<sub>ROH</sub> (%)</th><th>mtDNA CR</th><th>ENA run</th></tr></thead><tbody>
      ${rows.map(s => html`<tr><td><b>${s.sample}</b></td><td><span class="dot g-${s.grp}"></span>${s.group_label}</td><td class="n">${num(s.depth_x)}</td><td>${bar(num(s.het_pct, 3), hmax, col[s.grp])}</td><td>${bar(num(s.froh_pct), fmax, col[s.grp])}</td><td>${s.cr_haplotype}</td>
        <td><a href="https://www.ebi.ac.uk/ena/browser/view/${s.ena_run}" target="_blank" rel="noopener">${s.ena_run}</a></td></tr>`)}</tbody></table>
      ${rows.length ? "" : html`<p class="note">No samples match.</p>`}<p class="note">Sample IDs only. Depth: autosomal mean, duplicates excluded. Values come from the rack analysis snapshot.</p>`;
    }
    if (tab === "datasets") return html`<div class="row" style="margin-bottom:12px"><span class="note">Public, open-access records at ENA.</span><span class="spacer"></span><a class="btn alt sm" href="/api/export/datasets.csv">⬇ CSV</a></div>
      <table><thead><tr><th>Type</th><th>Accession</th><th>Description</th></tr></thead><tbody>${D.items.map(d => html`<tr><td>${d.kind}</td><td><a href="${d.url}" target="_blank" rel="noopener">${d.accession}</a></td><td>${d.title}<br><span class="note">${d.note}</span></td></tr>`)}</tbody></table>`;
    if (tab === "results") return html`<div class="row" style="margin-bottom:12px"><span class="note">Every value shows the file it came from.</span><span class="spacer"></span><a class="btn alt sm" href="/api/export/facts.csv">⬇ CSV</a></div>
      <table><thead><tr><th>Result</th><th>Value</th><th>Source</th></tr></thead><tbody>${F.items.map(f => html`<tr><td>${f.key.replaceAll("_", " ")}</td><td>${vals(f.value).slice(0, 90)}</td><td class="note">${f.source}</td></tr>`)}</tbody></table>`;
    if (tab === "public") {
      const rowsP = PB.items.filter(x => pscope === "all" || x.malaysia || x.singapore || x.own);
      return html`<p class="note" style="margin:0 0 12px">${PB.note}</p>
        <div class="row" style="margin-bottom:12px"><div class="tabs" id="ps" style="margin:0"><button class="${pscope === "malaysia" ? "on" : ""}" data-p="malaysia">Malaysia and Singapore</button><button class="${pscope === "all" ? "on" : ""}" data-p="all">All species data (${new Set(PB.items.map(x => x.accession)).size} BioProjects)</button></div><span class="spacer"></span><a class="btn alt sm" href="/api/export/public.csv">Download CSV</a></div>
        <table><thead><tr><th>BioProject</th><th>Type</th><th class="n">Runs</th><th class="n">Samples</th><th class="n">Gb</th><th>Countries</th><th>Title</th></tr></thead><tbody>${rowsP.map(x => html`<tr><td><a href="${x.url}" target="_blank" rel="noopener"><b>${x.accession}</b></a>${x.own ? html` <span class="st done">ours</span>` : ""}${x.malaysia && !x.own ? html` <span class="st running">Malaysia</span>` : ""}${x.singapore ? html` <span class="st">Singapore</span>` : ""}</td><td>${x.strategy}</td><td class="n">${x.runs}</td><td class="n">${x.samples}</td><td class="n">${x.gb}</td><td>${x.countries}</td><td>${x.title}</td></tr>`)}</tbody></table>
        <h3 style="margin:26px 0 10px">Malaysia- and Singapore-linked records</h3><table><thead><tr><th>Record</th><th>Place</th><th>Detail</th></tr></thead><tbody>${PB.records.map(r => html`<tr><td>${accChip(r)}</td><td>${r.place}</td><td>${r.detail}<br><span class="note">checked ${r.verified}</span></td></tr>`)}</tbody></table>`;
    }
    if (tab === "subs") return SB.items.length ? html`<table><thead><tr><th>Sample</th><th>Species</th><th>Site</th><th>Collected</th><th>Type</th><th>Accession</th></tr></thead><tbody>${SB.items.map(x => html`<tr><td><b>${x.sample_id}</b></td><td>${x.species}</td><td>${x.site}</td><td>${x.collected}</td><td>${x.data_type}</td><td>${x.accession ? html`<a href="https://www.ebi.ac.uk/ena/browser/view/${x.accession}" target="_blank" rel="noopener">${x.accession}</a>` : "none yet"}</td></tr>`)}</tbody></table>` : html`<p class="note">No approved submissions yet. <a href="#/submit">Submit sample data</a>.</p>`;
    return html`<ul class="steps">${L.items.map(l => html`<li style="display:block"><b>${l.title}</b><br><span class="note">${l.authors.split(",").slice(0, 3).join(",")}${l.authors.split(",").length > 3 ? " et al." : ""} · ${l.journal} ${l.year}${l.doi ? html` · <a href="https://doi.org/${l.doi}" target="_blank" rel="noopener">doi</a>` : ""}</span></li>`)}</ul>`;
  };
  show(view, html`<h2 class="page">Data retrieval</h2><p class="lead">Browse genomes, public accessions, key results and literature. Open, sample-ID-level data only. Not sure where something is? Ask the Hub.</p><p>${waBtn("Ask SEATRU about data", "Hello SEATRU, I would like to access data from the Sea Turtle Genomics Hub.")} <a class="btn alt sm" href="#/submit">Submit data</a></p>
    <div class="tabs" id="tabs">${[["genomes", "Genomes"], ["datasets", "Our ENA runs"], ["public", "Public BioProjects"], ["results", "Key results"], ["subs", "Submitted data"], ["lit", "Literature"]].map(([k, n]) => html`<button data-t="${k}" class="${k === tab ? "on" : ""}">${n}</button>`)}</div>
    <div class="card" id="pane"></div>`);
  const draw = () => { show($("#pane"), body()); const sq = $("#sq"); if (sq) { sq.oninput = () => { q = sq.value.toLowerCase(); const p = sq.selectionStart; draw(); const n = $("#sq"); n.focus(); n.setSelectionRange(p, p); }; $("#sg").onchange = e => { grp = e.target.value; draw(); }; } };
  $("#tabs").onclick = e => { if (!e.target.dataset.t) return; tab = e.target.dataset.t; $("#tabs .on").classList.remove("on"); e.target.classList.add("on"); draw(); };
  $("#pane").onclick = e => { const b = e.target.closest("[data-p]"); if (b) { pscope = b.dataset.p; draw(); } };
  draw();
};

V.proposals = async () => {
  show(view, html`<h2 class="page">Proposal submission</h2><p class="lead">Write your research proposal. The AI assistant scores completeness as you type and shows related hub data. Save a draft, then submit it for review by the Scientific Coordinator and Team Leader.</p><p>${waBtn("Talk to SEATRU about proposals", "Hello SEATRU, I would like to discuss a research proposal.")}</p>
  <div class="grid g2" id="parea"><div class="card"><h3>New proposal</h3><form class="f" id="pf">
    <label>Name<input name="name" required minlength="2" maxlength="80"></label><label>UMT email<input name="email" type="email" required placeholder="name@umt.edu.my"></label>
    <label class="full">Title<input name="title" required minlength="4" maxlength="160"></label>
    <label class="full">Aims<textarea name="aims" rows="4" maxlength="4000" placeholder="What question will you answer, and why does it matter?"></textarea></label>
    <label class="full">Methods<textarea name="methods" rows="4" maxlength="4000" placeholder="Samples, sequencing, analyses, statistics"></textarea></label>
    <label class="full">Data needed<textarea name="data_needed" rows="2" maxlength="2000" placeholder="Existing hub data, new sequencing, public datasets"></textarea></label>
    <label class="full">Timeline<textarea name="timeline" rows="2" maxlength="1000" placeholder="Months or dates; permit and ethics steps"></textarea></label>
    <div class="full row"><button class="btn alt" data-submit="0">Save draft</button><button class="btn" data-submit="1">Submit for review</button><span class="note" id="pmsg">Prototype: use test details only.</span></div>
  </form></div><div class="ai" id="pcheck"><h4>AI proposal check</h4><p class="note">Start writing; the check updates as you type.</p></div></div>`);
  const f = $("#pf");
  const live = debounce(async () => {
    const d = Object.fromEntries(new FormData(f));
    try { const c = await api("/api/proposals/check", { title: d.title, aims: d.aims, methods: d.methods, data_needed: d.data_needed, timeline: d.timeline }); show($("#pcheck"), checkView(c)); } catch (e) { /* ignore */ }
  }, 600);
  f.addEventListener("input", live);
  let submit = false;
  f.addEventListener("click", e => { if (e.target.dataset.submit !== undefined) submit = e.target.dataset.submit === "1"; });
  f.onsubmit = async e => {
    e.preventDefault();
    try {
      const d = Object.fromEntries(new FormData(f));
      const r = await api("/api/proposals", { ...d, submit });
      show($("#parea"), html`<div class="card" style="grid-column:1/-1"><h3>${r.status === "draft" ? "Draft saved" : "Proposal submitted"}</h3><p>Reference: <b style="font-size:20px">${r.ref}</b> · AI completeness ${r.check.score}/100 (${r.check.level})</p>
        <p class="note">${r.status === "draft" ? "Track it with your email to submit the draft when ready." : "A reviewer will look at it. You can follow the status under Track."}</p><a class="btn alt sm" href="#/track">Track</a></div>`);
    } catch (err) { $("#pmsg").innerHTML = html`<span class="err">${err.message}</span>`.s; }
  };
};
function checkView(c) {
  const colr = c.score >= 85 ? "var(--ok)" : c.score >= 60 ? "var(--indigo)" : "var(--bad)";
  return html`<h4>AI proposal check</h4><div class="row"><div class="ring" style="--p:${c.score};--c:${colr}"><span>${c.score}</span></div><div><b>${c.level}</b><br><span class="note">completeness score out of 100</span></div></div>
  ${c.flags.map(x => html`<p class="warn">${x}</p>`)}
  ${c.gaps.length ? html`<p style="margin:12px 0 2px"><b>To improve</b></p><ul>${c.gaps.map(g => html`<li>${g}</li>`)}</ul>` : html`<p class="ok">All sections look complete.</p>`}
  ${c.suggested_analyses.length ? html`<p style="margin:10px 0 2px"><b>Analyses that fit</b></p>${c.suggested_analyses.map(a => html`<span class="pill">${a.name}</span>`)}` : ""}
  ${c.related.length ? html`<p style="margin:10px 0 2px"><b>Related hub data</b></p><ul>${c.related.map(r => html`<li>${r.title} <span class="note">(${r.kind})</span></li>`)}</ul>` : ""}
  ${(c.grants || []).length ? html`<p style="margin:10px 0 2px"><b>Funders that may fit</b></p><ul>${c.grants.map(g => html`<li><a href="${g.url}" target="_blank" rel="noopener">${g.name}</a> <span class="note">${g.funder}</span></li>`)}</ul>` : ""}`;
}

V.track = async () => {
  show(view, html`<h2 class="page">Track your request or proposal</h2><p class="lead">Enter the reference you received and your UMT email.</p>
  <div class="grid g2"><div class="card"><form class="f" id="tf"><label>Reference<input name="ref" required placeholder="REQ-, PRP- or SUB- reference"></label><label>UMT email<input name="email" type="email" required></label>
  <div class="full row"><button class="btn">Check status</button><span class="note" id="tmsg"></span></div></form></div><div id="tres"></div></div>`);
  $("#tf").onsubmit = async e => {
    e.preventDefault(); const d = Object.fromEntries(new FormData($("#tf"))); const px = d.ref.toUpperCase().slice(0, 3), pro = px === "PRP", ep = { PRP: "/api/proposals/track", SUB: "/api/submissions/track" }[px] || "/api/requests/track";
    try {
      const r = await api(ep, d); $("#tmsg").textContent = "";
      const canSubmit = pro && ["draft", "changes_requested"].includes(r.status);
      show($("#tres"), html`<div class="card"><h3>${r.ref}</h3><p>${stat(r.status)} <span class="note">${r.created}</span></p><p><b>${r.title || r.analysis}</b></p>${r.summary ? html`<p class="note">${r.summary}</p>` : ""}
        ${r.note ? html`<p><b>Reviewer note:</b> ${r.note}</p>` : ""}${pro ? html`<p class="note">AI completeness: ${r.check.score || 0}/100</p>` : ""}
        ${canSubmit ? html`<button class="btn" id="subDraft">Submit for review</button>` : ""}</div>`);
      const sd = $("#subDraft"); if (sd) sd.onclick = async () => { try { await api("/api/proposals/submit", d); $("#tf").requestSubmit(); } catch (x) { $("#tmsg").innerHTML = html`<span class="err">${x.message}</span>`.s; } };
    } catch (err) { $("#tmsg").innerHTML = html`<span class="err">${err.message}</span>`.s; $("#tres").innerHTML = ""; }
  };
};

V.team = async () => {
  const t = await api("/api/team");
  show(view, html`<h2 class="page">Team and review routing</h2><p class="lead">${t.note}</p>
  <div class="grid g3">${t.roles.map(r => html`<div class="card"><h3>${r.role}${r.count > 1 ? ` ×${r.count}` : ""}</h3><p class="note" style="margin:0">${r.focus}</p></div>`)}</div>
  <div class="card" style="margin-top:18px"><h3>Who handles what (suggested)</h3><table><tbody>${t.routing.map(r => html`<tr><td><b>${r.area}</b></td><td>${r.who}</td></tr>`)}</tbody></table></div>
  <p class="note" style="margin-top:12px">Source: <a href="https://seatru.umt.edu.my/our-team/" target="_blank" rel="noopener">seatru.umt.edu.my/our-team</a>. Roles only; no personal details are stored in the hub.</p>`);
};

const RFLOW = { submitted: ["under_review", "rejected"], under_review: ["approved", "rejected"], approved: ["running"], running: ["done"], rejected: [], done: [] };
const SFLOW = { submitted: ["approved", "rejected"], approved: [], rejected: [] };
const PFLOW = { submitted: ["under_review"], under_review: ["accepted", "changes_requested"], changes_requested: [], accepted: [] };
V.review = async () => {
  const tok = sessionStorage.getItem("umt-token") || "";
  if (!tok) {
    show(view, html`<h2 class="page">Reviewer</h2><p class="lead">Reviewers enter the reviewer token. Approving a request only changes its status; it never starts anything on rack.</p>
    <div class="card" style="max-width:460px"><form class="f" id="kf"><label class="full">Reviewer token<input name="t" type="password" required autocomplete="off"></label><div class="full row"><button class="btn">Open queue</button><span class="note" id="kmsg"></span></div></form></div>`);
    $("#kf").onsubmit = async e => { e.preventDefault(); const t = new FormData($("#kf")).get("t"); try { await api("/api/admin/queue", undefined, { "X-Admin-Token": t }); sessionStorage.setItem("umt-token", t); route(); } catch { $("#kmsg").innerHTML = html`<span class="err">Token not accepted.</span>`.s; } };
    return;
  }
  let Q; try { Q = await api("/api/admin/queue", undefined, { "X-Admin-Token": tok }); } catch { sessionStorage.removeItem("umt-token"); return route(); }
  const act = (kind, r, flow) => html`<td>${(flow[r.status] || []).map(s => html`<button class="btn sm ${s === "rejected" || s === "changes_requested" ? "ghost" : "alt"}" data-kind="${kind}" data-ref="${r.ref}" data-s="${s}">${s.replace("_", " ")}</button> `)}</td>`;
  show(view, html`<div class="row"><h2 class="page">Reviewer queue</h2><span class="spacer"></span><button class="btn ghost sm" id="lo">Sign out</button></div>
  <p class="lead">Moving a request to "running" only records the decision. Running a pipeline stays a separate step with its own approval.</p>
  <div class="card"><h3>Analysis requests (${Q.requests.length})</h3><div class="row" style="margin-bottom:8px"><input id="note" placeholder="Optional note for the student" style="flex:1"></div>
  <table><thead><tr><th>Ref</th><th>Student</th><th>Analysis / data</th><th>Summary</th><th>AI flags</th><th>Status</th><th>Action</th></tr></thead><tbody>${Q.requests.map(r => { const a = JSON.parse(r.ai_json || "{}"); return html`<tr><td><b>${r.ref}</b><br><span class="note">${r.created.slice(0, 10)}</span></td><td>${r.name}<br><span class="note">${r.email}<br>sup: ${r.supervisor || "-"}</span></td>
    <td>${r.analysis}<br><span class="note">${r.data_type}</span></td><td style="max-width:280px">${r.summary}</td><td class="note">${(a.missing || []).length} missing${(a.flags || []).length ? html`<br><b class="err">${a.flags.length} flag</b>` : ""}</td><td>${stat(r.status)}</td>${act("requests", r, RFLOW)}</tr>`; })}</tbody></table>${Q.requests.length ? "" : html`<p class="note">No requests yet.</p>`}</div>
  <div class="card" style="margin-top:18px"><h3>Proposals (${Q.proposals.length})</h3><table><thead><tr><th>Ref</th><th>Student</th><th>Title</th><th>AI score</th><th>Status</th><th>Action</th></tr></thead><tbody>${Q.proposals.map(r => { const c = JSON.parse(r.ai_json || "{}"); return html`<tr><td><b>${r.ref}</b></td><td>${r.name}<br><span class="note">${r.email}</span></td><td style="max-width:320px">${r.title}<br><span class="note">${r.aims.slice(0, 160)}</span></td><td>${c.score ?? ""}</td><td>${stat(r.status)}</td>${act("proposals", r, PFLOW)}</tr>`; })}</tbody></table>${Q.proposals.length ? "" : html`<p class="note">No submitted proposals yet.</p>`}</div>
  <div class="card" style="margin-top:18px"><h3>Data submissions (${(Q.submissions || []).length})</h3><table><thead><tr><th>Ref</th><th>Student</th><th>Sample</th><th>Site / date</th><th>Type / accession</th><th>Status</th><th>Action</th></tr></thead><tbody>${(Q.submissions || []).map(r => html`<tr><td><b>${r.ref}</b></td><td>${r.name}<br><span class="note">${r.email}</span></td><td>${r.sample_id}<br><span class="note">${r.species}</span></td><td>${r.site}<br><span class="note">${r.collected}${r.lat != null ? ` · ${r.lat}, ${r.lon}` : ""}</span></td><td>${r.data_type}<br><span class="note">${r.accession || "no accession"} · ${r.storage || ""}</span><br><span class="note">${r.notes || ""}</span></td><td>${stat(r.status)}</td>${act("submissions", r, SFLOW)}</tr>`)}</tbody></table>${(Q.submissions || []).length ? "" : html`<p class="note">No submissions yet.</p>`}</div>
  <div class="card" style="margin-top:18px"><h3>Recent activity</h3><ul class="steps">${Q.events.map(e => html`<li><span>${e.kind} · ${e.ref}</span><span class="note">${e.ts.slice(0, 16).replace("T", " ")} · ${e.actor}</span></li>`)}</ul></div>`);
  $("#lo").onclick = () => { sessionStorage.removeItem("umt-token"); route(); };
  view.onclick = async e => { const b = e.target.closest("[data-ref]"); if (!b) return; try { await api(`/api/admin/${b.dataset.kind}/${b.dataset.ref}/status`, { status: b.dataset.s, note: $("#note").value }, { "X-Admin-Token": tok }); route(); } catch (x) { alert(x.message); } };
};

/* ---------- v2: WhatsApp, news, map, grants, ongoing, data submission ---------- */
let WA = ""; // SEATRU WhatsApp number (digits) from the server; empty = WhatsApp opens its own contact chooser
const waLink = text => `https://wa.me/${WA}?text=${encodeURIComponent(text)}`;
const waShare = text => `https://wa.me/?text=${encodeURIComponent(text)}`; // never uses SEATRU's number
const waBtn = (label, text) => html`<a class="btn wa" href="${waLink(text)}" target="_blank" rel="noopener">${label}</a>`;
const fmtTime = ts => ts ? new Date(ts * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "";

V.news = async () => {
  let scope = "global";
  show(view, html`<h2 class="page">Research news</h2><p class="lead">Sea turtle research from around the world and from Malaysia. Papers come from PubMed, headlines from public news feeds. Automatic results, not vetted by SEATRU.</p>
    <div class="tabs" id="nt"><button class="on" data-s="global">Global</button><button data-s="malaysia">Malaysia</button></div><div id="nbody"></div>`);
  const badge = f => f.status === "fresh" ? html`<span class="st done">updated ${fmtTime(f.fetched)}</span>` : f.status === "stale" ? html`<span class="st under_review">saved copy from ${fmtTime(f.fetched)}</span>` : html`<span class="st rejected">feed unavailable</span>`;
  const list = (f, kind) => f.items.length ? html`<ul class="steps news">${f.items.map(i => html`<li style="display:block"><a href="${i.url}" target="_blank" rel="noopener"><b>${i.title}</b></a><br>
      <span class="note">${i.source}${i.authors ? " · " + i.authors : ""} · ${i.date}${i.doi ? html` · <a href="https://doi.org/${i.doi}" target="_blank" rel="noopener">doi</a>` : ""}</span>
      <a class="note" href="${waShare(i.title + " " + i.url)}" target="_blank" rel="noopener" title="Share on WhatsApp"> · share on WhatsApp</a></li>`)}</ul>`
    : html`<p class="note">${f.status === "unavailable" ? "This feed could not be reached just now. Try again later; nothing is shown rather than guessing." : "No matching items."}</p>`;
  const load = async () => {
    show($("#nbody"), html`<div class="card"><div class="skel" style="width:50%"></div><br><div class="skel"></div></div>`);
    try {
      const r = await api("/api/news?scope=" + scope);
      show($("#nbody"), html`<div class="grid g2"><div class="card"><h3>Research papers · PubMed</h3><p>${badge(r.papers)}</p>${list(r.papers)}</div>
        <div class="card"><h3>Headlines · news feeds</h3><p>${badge(r.headlines)}</p>${list(r.headlines)}</div></div>
        <p class="note" style="margin-top:12px">Refreshed at most every 6 hours. Want this explained? <a href="#/" id="askNews">Ask the Hub</a>.</p>`);
      $("#askNews").onclick = e => { e.preventDefault(); openDrawer(); };
    } catch (e) { show($("#nbody"), html`<div class="card"><p class="err">${e.message}</p></div>`); }
  };
  $("#nt").onclick = e => { if (!e.target.dataset.s) return; scope = e.target.dataset.s; $("#nt .on").classList.remove("on"); e.target.classList.add("on"); load(); };
  load();
};

function mapKit(M, G) {
  const px = (lon, lat) => [(lon - M.bbox[0]) * 100, (M.bbox[3] - lat) * 100];
  const pts = [...G.sites.map(s => ({ ...s, label: s.name, type: s.kind })), ...G.submissions.map(s => ({ name: `Sample ${s.sample_id}`, label: `Sample ${s.sample_id}`, type: "submission", lat: s.lat, lon: s.lon, note: `${s.species} · ${s.site} · ${s.data_type} · collected ${s.collected}`, source: "approved data submission", records: [] }))];
  const KIND = { umt: ["SEATRU genome sites", "var(--plum)"], literature: ["Literature locality", "var(--indigo)"], analysis: ["Analysis region", "var(--dim)"], submission: ["Submitted data", "var(--teal)"], public: ["Public records (country level)", "var(--pink)"] };
  const views = { all: "300 150 2100 800", pen: "300 240 650 640", bor: "1280 190 1100 700" };
  const SC = { all: 2.4, pen: 0.8, bor: 1.3 }, LAB = { all: 0, pen: 13, bor: 20 };
  const lab = p => p.label.split(",")[0].replace(" (public records)", "") + (p.records && p.records.length ? ` · ${p.records.length} record${p.records.length > 1 ? "s" : ""}` : "");
  const order = [...pts.keys()].sort((x, y) => (pts[y].type === "submission") - (pts[x].type === "submission")); // submitted data underneath, sites on top
  const drawDots = k => html`${order.map(i => { const p = pts[i], [x, y] = px(p.lon, p.lat), c = SC[k]; return html`<g class="mk" data-i="${i}" tabindex="0" role="button" aria-label="${p.label}">${p.type === "umt" || p.type === "submission" ? html`<circle class="ping" cx="${x}" cy="${y}" r="${14 * c}" fill="none" stroke="${KIND[p.type][1]}" stroke-width="${3 * c}"/>` : ""}<circle cx="${x}" cy="${y}" r="${20 * c}" fill="${KIND[p.type][1]}" opacity=".25"/><circle cx="${x}" cy="${y}" r="${12 * c}" fill="${KIND[p.type][1]}" stroke="#fff" stroke-width="${4 * c}"/><text x="${x}" y="${y + 5 * c}" text-anchor="middle" class="mkn" style="font-size:${15 * c}px">${i + 1}</text>${LAB[k] && p.type !== "submission" ? html`<text class="mlab" x="${x + 17 * c}" y="${y + LAB[k] * 0.35}" style="font-size:${LAB[k]}px">${lab(p)}</text>` : ""}</g>`; })}`;
  return { M, G, pts, KIND, views, drawDots };
}
const accChip = r => html`<a class="acc" href="${r.url}" target="_blank" rel="noopener" title="${r.title}. ${r.detail}"><b>${r.accession}</b><small>${r.kind}</small></a>`;
function mapBlock(k, compact) {
  const { M, G, pts, KIND, views, drawDots } = k, v0 = compact ? "pen" : "all";
  return html`<p class="note" style="margin:0 0 14px"><b>${G.public.studies} public <i>Chelonia mydas</i> BioProjects</b> (${G.public.runs.toLocaleString()} runs) are listed in the hub, ${G.public.malaysia_linked} linked to Malaysia. Markers show where the hub's own genomes and the Malaysia- and Singapore-linked public records come from. <a href="#/data/public">See all public BioProjects</a></p>
    <div class="tabs" id="mv"><button class="${v0 === "all" ? "on" : ""}" data-v="all">All Malaysia</button><button class="${v0 === "pen" ? "on" : ""}" data-v="pen">Peninsular</button><button data-v="bor">Borneo</button></div>
    <div class="grid g2 ${compact ? "mapcompact" : ""}" style="grid-template-columns:${compact ? "1.7fr 1fr" : "2fr 1fr"};align-items:start"><div class="card" style="padding:10px;${compact ? "" : "position:sticky;top:120px"}"><svg id="msvg" viewBox="${views[v0]}" role="img" aria-label="Map of Malaysia with sampling sites" style="width:100%;height:auto;display:block">
      ${M.countries.filter(c => c.iso !== "MYS").map(c => html`<path d="${c.path}" class="land"/>`)}${M.countries.filter(c => c.iso === "MYS").map(c => html`<path d="${c.path}" class="my"/>`)}<g id="dots">${drawDots(v0)}</g></svg></div>
      <div class="card"><h3>Places</h3><ol class="places" id="places">${pts.map((p, i) => html`<li data-i="${i}" tabindex="0"><span class="pdot" style="background:${KIND[p.type][1]}"></span><div><b>${p.label}</b>${p.samples != null ? html` <span class="st">${p.samples} genomes</span>` : ""}<br><span class="note">${p.note}</span><span class="note src"><br>Source: ${p.source}</span>${(p.records || []).length ? html`<div class="accs">${p.records.map(accChip)}</div>` : ""}</div></li>`)}</ol>
      <div class="note">${Object.values(KIND).map(([n, c]) => html`<span class="pdot" style="background:${c}"></span>${n} &nbsp;`)}</div>
      ${(G.unplaced || []).length ? html`<div class="unpl"><h3 style="margin:16px 0 8px">Malaysia, place not stated</h3><p class="note" style="margin:0 0 8px">Public records whose source gives only the country, so they are not pinned.</p><div class="accs">${G.unplaced.map(accChip)}</div></div>` : ""}
      ${compact ? html`<p style="margin-top:14px"><a class="btn sm" href="#/map">Open the full map <span class="arr" aria-hidden="true">↗</span></a></p>` : html`<p style="margin-top:12px"><a class="btn alt sm" href="#/submit">Submit your sample data</a> ${waBtn("Ask about a site", "Hello SEATRU, I have a question about sampling sites on the hub map.")}</p>`}</div></div>`;
}
function wireMap(k) {
  $("#mv").onclick = e => { const v = e.target.dataset.v; if (!v) return; $("#mv .on").classList.remove("on"); e.target.classList.add("on"); $("#msvg").setAttribute("viewBox", k.views[v]); show($("#dots"), k.drawDots(v)); };
  const pick = i => { document.querySelectorAll("#places li").forEach(li => li.classList.toggle("sel", li.dataset.i === String(i))); document.querySelectorAll(".mk").forEach(m => m.classList.toggle("sel", m.dataset.i === String(i))); };
  view.onclick = e => { const t = e.target.closest("[data-i]"); if (t) pick(t.dataset.i); };
  view.onkeydown = e => { if (e.key === "Enter") { const t = e.target.closest("[data-i]"); if (t) pick(t.dataset.i); } };
}
V.map = async () => {
  const [M, G] = await Promise.all([fetch("/static/my_map.json").then(r => r.json()), api("/api/map")]), k = mapKit(M, G);
  show(view, html`<h2 class="page">Malaysia map</h2><p class="lead">Where the hub's genomes were collected and related localities. ${G.note}</p>${mapBlock(k, false)}
    <p class="note" style="margin-top:10px">Outlines: Natural Earth via datasets/geo-countries, simplified. Coordinates looked up with OpenStreetMap and rounded to about 10 km.</p>`);
  wireMap(k);
};

V.grants = async () => {
  const G = await api("/api/grants"); let sc = "";
  const cards = () => html`${G.items.filter(g => !sc || g.scope === sc).map(g => html`<div class="card acard"><div class="row"><h4 style="flex:1">${g.name}</h4><span class="pill">${g.scope === "malaysia" ? "Malaysia" : "Global"}</span></div>
    <div class="meta"><b>${g.funder}</b></div><p>${g.summary}</p><div class="meta note">Focus: ${g.focus} · page checked ${g.verified_on}</div>
    <div class="row"><a class="btn alt sm" href="${g.url}" target="_blank" rel="noopener">Open funder page ↗</a>${waBtn("Discuss", `Hello SEATRU, I am interested in the grant: ${g.name} (${g.funder}).`)}</div></div>`)}`;
  show(view, html`<h2 class="page">Grants and funding</h2><p class="lead">A directory of funders relevant to sea turtle and conservation genomics. ${G.note}</p>
    <div class="tabs" id="gt"><button class="on" data-s="">All</button><button data-s="malaysia">Malaysia</button><button data-s="global">Global</button></div><div class="grid g3" id="gc"></div>
    <div class="card" style="margin-top:18px"><b>Which grant fits my proposal?</b> <span class="note">Write your proposal and the AI check suggests funders; or ask the helper.</span><p><a class="btn sm" href="#/proposals">Check a proposal</a> <button class="btn alt sm" id="gAsk">Ask the Hub about grants</button></p></div>`);
  const fill = () => show($("#gc"), cards()); fill();
  $("#gt").onclick = e => { if (e.target.dataset.s === undefined) return; sc = e.target.dataset.s; $("#gt .on").classList.remove("on"); e.target.classList.add("on"); fill(); };
  $("#gAsk").onclick = () => ask("Which grants can fund sea turtle conservation research?");
};

V.ongoing = async () => {
  const O = await api("/api/ongoing");
  const done = O.pipeline.filter(p => p.state === "done").length;
  const cls = s => s === "done" ? "done" : s === "running" ? "running" : "under_review";
  show(view, html`<h2 class="page">Ongoing research</h2><p class="lead">Live status of the green turtle genome project and the analyses currently approved or running through the hub.</p>
    <div class="card" style="margin-bottom:20px"><h3>Green turtle genomes · ${done} of ${O.pipeline.length} steps done</h3>${stepper(O.pipeline)}</div><div class="grid g2"><div class="card"><h3>Step detail</h3>
      <div class="bar2" style="height:12px;margin-bottom:12px"><i style="width:${100 * done / O.pipeline.length}%;background:var(--plum)"></i></div>
      <ul class="steps">${O.pipeline.map(p => html`<li>${p.step}<span class="st ${cls(p.state)}">${p.state}</span></li>`)}</ul></div>
    <div class="card"><h3>Through the hub</h3><div class="grid" style="grid-template-columns:1fr 1fr"><div class="kpi"><b>${O.proposals_accepted}</b><span>proposals accepted</span></div><div class="kpi"><b>${O.submissions_approved}</b><span>data submissions approved</span></div></div>
      <h3 style="margin-top:16px">Analyses approved or running</h3>
      ${O.requests.length ? html`<table><tbody>${O.requests.map(r => html`<tr><td>${r.analysis}</td><td>${stat(r.status)}</td><td class="n">${r.n}</td></tr>`)}</tbody></table>` : html`<p class="note">None right now. <a href="#/analysis">Request an analysis</a>.</p>`}
      <p style="margin-top:14px">${waBtn("Ask about progress", "Hello SEATRU, could you share an update on the green turtle genome project?")}</p></div></div>
    <p class="note" style="margin-top:12px">Steps come from the rack project status. Approving a request in the hub records a decision only; a run on rack is a separate approval.</p>`);
};

V.submit = async () => {
  const A = await api("/api/analyses");
  show(view, html`<h2 class="page">Data submission</h2><p class="lead">Register a sample or dataset you hold. You submit metadata only (no files, no personal details). After a reviewer approves it, it appears under Data and on the map.</p>
  <div class="grid g2" id="sarea"><div class="card"><h3>Sample metadata</h3><form class="f" id="sf">
    <label>Name<input name="name" required minlength="2" maxlength="80"></label><label>UMT email<input name="email" type="email" required placeholder="name@umt.edu.my"></label>
    <label>Sample ID<input name="sample_id" required pattern="[A-Za-z0-9_.\\-]{2,40}" placeholder="e.g. RD-101 (a code, not a name)"></label><label>Species<input name="species" value="Chelonia mydas" maxlength="80"></label>
    <label>Site<input name="site" required maxlength="120" placeholder="e.g. Pulau Redang"></label><label>Collected (YYYY-MM)<input name="collected" required pattern="\\d{4}-\\d{2}(-\\d{2})?" placeholder="2026-05"></label>
    <label>Data type<select name="data_type">${A.data_types.map(d => html`<option>${d}</option>`)}</select></label><label>ENA accession (if public)<input name="accession" maxlength="30" placeholder="ERR… or PRJEB…"></label>
    <label>Latitude (optional)<input name="lat" type="number" step="0.0001" min="0.8" max="7.6"></label><label>Longitude (optional)<input name="lon" type="number" step="0.0001" min="99" max="119.6"></label>
    <label class="full">Where the data is kept<input name="storage" maxlength="200" placeholder="server, drive or repository"></label>
    <label class="full">Notes<textarea name="notes" rows="3" maxlength="500" placeholder="Permit reference, tissue type, anything a reviewer should know"></textarea></label>
    <div class="full row"><button class="btn" id="ssub">Submit for review</button><span class="note" id="smsg">Prototype: use test details only.</span></div></form></div>
    <div class="ai"><h4>Before you submit</h4><ul><li>Use a sample code. Never a person's name.</li><li>Map positions are rounded to about 10 km to protect nesting sites.</li><li>Only metadata is stored; raw files stay where they are.</li><li>A reviewer approves each submission. Nothing is public before that.</li></ul><p>${waBtn("Ask SEATRU first", "Hello SEATRU, I would like to submit sample data to the hub. Who should I speak to?")}</p></div></div>`);
  $("#sf").onsubmit = async e => {
    e.preventDefault(); $("#ssub").disabled = true;
    const d = Object.fromEntries(new FormData($("#sf")));
    ["lat", "lon"].forEach(k => { d[k] = d[k] === "" ? null : Number(d[k]); });
    try {
      const r = await api("/api/submissions", d);
      show($("#sarea"), html`<div class="card" style="grid-column:1/-1"><h3>Submission received</h3><p>Reference: <b style="font-size:20px">${r.ref}</b></p><p class="note">${r.message}${r.lat ? ` Map position stored as ${r.lat}, ${r.lon}.` : ""}</p><a class="btn alt sm" href="#/track">Track it</a></div>`);
    } catch (err) { $("#smsg").innerHTML = html`<span class="err">${err.message}</span>`.s; $("#ssub").disabled = false; }
  };
};

/* ---------- router ---------- */
const EYEBROW = { analysis: "Bioinformatics analysis", data: "Data retrieval", proposals: "Proposal submission", news: "Research news", map: "Malaysia map", grants: "Grants and funding", ongoing: "Ongoing research", submit: "Data submission", track: "Track", team: "Team", review: "Reviewer" };
$("#burger").onclick = () => { const n = $("#nav"); n.classList.toggle("open"); $("#burger").setAttribute("aria-expanded", n.classList.contains("open")); };
addEventListener("click", e => { if (!e.target.closest("#nav details")) document.querySelectorAll("#nav details[open]").forEach(d => { d.open = false; }); });
async function route() {
  const r = (location.hash.replace(/^#\/?/, "") || "").split("/")[0];
  document.body.dataset.route = r;
  document.querySelectorAll("#nav a").forEach(a => a.classList.toggle("on", a.dataset.r === r));
  document.querySelectorAll("#nav details").forEach(d => { d.classList.toggle("on", !!d.querySelector("a.on")); d.open = false; });
  $("#nav").classList.remove("open"); $("#burger").setAttribute("aria-expanded", "false");
  if (!(r in V)) return show(view, html`<div class="card"><h3>Not found</h3><a href="#/">Back to the overview</a></div>`);
  view.onclick = null; SeqStage.stop(); skeleton();
  try { await V[r](); const hd = view.querySelector("h2.page"); if (hd && EYEBROW[r]) hd.insertAdjacentHTML("beforebegin", `<span class="eyebrow">${EYEBROW[r]}</span>`); } catch (e) { show(view, html`<div class="card"><h3>Something went wrong</h3><p class="err">${e.message}</p></div>`); }
  scrollTo(0, 0);
}
addEventListener("hashchange", route);
(async () => { try { WA = (await api("/api/config")).whatsapp || ""; } catch { /* buttons fall back to the contact chooser */ }
  show($("#footWa"), waBtn("Chat on WhatsApp", "Hello SEATRU, I have a question about the Genomics Hub.")); route(); })();
