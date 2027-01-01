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
setTheme(localStorage.getItem("umt-theme") || (matchMedia("(prefers-color-scheme:dark)").matches ? "dark" : "light"));
$("#themeBtn").onclick = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");

/* ---------- views ---------- */
const V = {};
V[""] = async () => {
  const o = await api("/api/overview"), h = o.headline;
  const kp = [[`${h.genomes} genomes`, `${range(h.depth_dedup)}x depth each`], [`${range(h.het_pct)} %`, "genome-wide heterozygosity"],
    [`${range(h.froh_wild)} vs ${range(h.froh_captive)} %`, "inbreeding F-ROH: wild vs captive"], [`${h.unrelated_pairs[0]}/${h.unrelated_pairs[1]}`, "sample pairs unrelated"]];
  const ex = ["How inbred are wild versus captive turtles?", "Where can I download the reads?", "Which analyses need 16S data?", "What is the heterozygosity?"];
  show(view, html`
  <section class="hero"><span class="chip">Chelonia mydas · first species</span>
    <h1>Whole genomes of Malaysian green turtles, ready to ask.</h1>
    <p>${h.genomes} adult female green turtles sequenced on the ${h.instrument} (${h.read_text}). Collected by the ${h.collected_by}. Ask a question, request an analysis, or submit a proposal.</p>
    <form class="askbox" id="heroAsk"><input id="heroQ" maxlength="300" placeholder="Ask the Hub anything about the data…" aria-label="Ask the Hub" autocomplete="off"><button class="btn">Ask ✦</button></form>
    <div class="sugg">${ex.map(q => html`<button type="button" data-q="${q}">${q}</button>`)}</div></section>
  <div class="grid g3" style="margin:18px 0">
    <a class="card tile" href="#/analysis"><div class="ico">🧬</div><b>Request an analysis</b><span>Pick from ${o.counts.analyses} bioinformatics analyses. The AI checks your request before it is sent.</span></a>
    <a class="card tile" href="#/data"><div class="ico">🗂</div><b>Retrieve data</b><span>${o.counts.samples} genomes, public ENA accessions, key results with their sources. CSV export.</span></a>
    <a class="card tile" href="#/proposals"><div class="ico">📝</div><b>Submit a proposal</b><span>Write it, get an instant completeness check, save a draft or submit it for review.</span></a>
  </div>
  <div class="grid g4">${kp.map(([b, s]) => html`<div class="card kpi"><b>${b}</b><span>${s}</span></div>`)}</div>
  <div class="grid g2" style="margin-top:18px">
    <div class="card"><h3>Project progress</h3><ul class="steps">${o.pipeline.map(p => html`<li>${p.step}${stat(p.state === "data downloaded" ? "under_review" : p.state)}</li>`)}</ul></div>
    <div class="card"><h3>Species in the hub</h3>${o.species.map(s => html`<p><b>${s.name}</b> <i>${s.latin}</i><br><span class="note">${s.genomes} genomes · ${s.bioproject}</span></p>`)}
      <p class="note">The hub is built to take more species from the department. Each new species uses the same pages and request flow.</p></div>
  </div>`);
  $("#heroAsk").onsubmit = e => { e.preventDefault(); const q = $("#heroQ").value.trim(); if (q.length >= 2) { $("#heroQ").value = ""; ask(q); } };
  view.querySelectorAll(".sugg button").forEach(b => b.onclick = () => ask(b.dataset.q));
  $("#foot").textContent = `Built from the rack analysis snapshot of ${o.generated.replace("T", " ")}. Research data only; not for clinical or veterinary diagnosis. Raw reads: ENA ${o.species[0].bioproject}.`;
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
  <p class="lead">Choose an analysis, describe your project, and the AI assistant tells you what is missing before you submit. A reviewer and Ibrahim approve each request; nothing runs automatically.</p>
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
  const [S, D, F, L] = await Promise.all([api("/api/samples"), api("/api/datasets"), api("/api/facts"), api("/api/literature")]);
  let tab = "genomes", q = "", grp = "";
  const fmax = Math.max(...S.items.map(s => s.froh_pct)), hmax = Math.max(...S.items.map(s => s.het_pct));
  const col = { wild: "var(--purple)", captive_healthy: "var(--orange)", captive_unhealthy: "var(--red)" };
  const bar = (v, m, c) => html`<div class="row" style="gap:8px"><div class="bar2" style="flex:1"><i style="width:${100 * v / m}%;background:${c}"></i></div><span>${v}</span></div>`;
  const vals = v => { try { const x = JSON.parse(v); return Array.isArray(x) ? x.join(", ") : String(x); } catch { return v; } };
  const body = () => {
    if (tab === "genomes") {
      const rows = S.items.filter(s => (!grp || s.grp === grp) && (!q || JSON.stringify(s).toLowerCase().includes(q)));
      return html`<div class="row" style="margin-bottom:12px"><input id="sq" placeholder="Search samples…" value="${q}" style="max-width:260px"><select id="sg" style="max-width:220px"><option value="">All groups</option>${S.groups.map(g => html`<option ${g === grp ? "selected" : ""}>${g}</option>`)}</select><span class="spacer"></span><a class="btn alt sm" href="/api/export/samples.csv">⬇ CSV</a></div>
      <table><thead><tr><th>Sample</th><th>Group</th><th class="n">Depth (x)</th><th>Het. (%)</th><th>F<sub>ROH</sub> (%)</th><th>mtDNA CR</th><th>ENA run</th></tr></thead><tbody>
      ${rows.map(s => html`<tr><td><b>${s.sample}</b></td><td><span class="dot g-${s.grp}"></span>${s.group_label}</td><td class="n">${num(s.depth_x)}</td><td>${bar(num(s.het_pct, 3), hmax, col[s.grp])}</td><td>${bar(num(s.froh_pct), fmax, col[s.grp])}</td><td>${s.cr_haplotype}</td>
        <td><a href="https://www.ebi.ac.uk/ena/browser/view/${s.ena_run}" target="_blank" rel="noopener">${s.ena_run}</a></td></tr>`)}</tbody></table>
      ${rows.length ? "" : html`<p class="note">No samples match.</p>`}<p class="note">Sample IDs only. Depth: autosomal mean, duplicates excluded. Values come from the rack analysis snapshot.</p>`;
    }
    if (tab === "datasets") return html`<div class="row" style="margin-bottom:12px"><span class="note">Public, open-access records at ENA.</span><span class="spacer"></span><a class="btn alt sm" href="/api/export/datasets.csv">⬇ CSV</a></div>
      <table><thead><tr><th>Type</th><th>Accession</th><th>Description</th></tr></thead><tbody>${D.items.map(d => html`<tr><td>${d.kind}</td><td><a href="${d.url}" target="_blank" rel="noopener">${d.accession}</a></td><td>${d.title}<br><span class="note">${d.note}</span></td></tr>`)}</tbody></table>`;
    if (tab === "results") return html`<div class="row" style="margin-bottom:12px"><span class="note">Every value shows the file it came from.</span><span class="spacer"></span><a class="btn alt sm" href="/api/export/facts.csv">⬇ CSV</a></div>
      <table><thead><tr><th>Result</th><th>Value</th><th>Source</th></tr></thead><tbody>${F.items.map(f => html`<tr><td>${f.key.replaceAll("_", " ")}</td><td>${vals(f.value).slice(0, 90)}</td><td class="note">${f.source}</td></tr>`)}</tbody></table>`;
    return html`<ul class="steps">${L.items.map(l => html`<li style="display:block"><b>${l.title}</b><br><span class="note">${l.authors.split(",").slice(0, 3).join(",")}${l.authors.split(",").length > 3 ? " et al." : ""} · ${l.journal} ${l.year}${l.doi ? html` · <a href="https://doi.org/${l.doi}" target="_blank" rel="noopener">doi</a>` : ""}</span></li>`)}</ul>`;
  };
  show(view, html`<h2 class="page">Data retrieval</h2><p class="lead">Browse genomes, public accessions, key results and literature. Open, sample-ID-level data only. Not sure where something is? Ask the Hub.</p>
    <div class="tabs" id="tabs">${[["genomes", "Genomes"], ["datasets", "Public datasets"], ["results", "Key results"], ["lit", "Literature"]].map(([k, n]) => html`<button data-t="${k}" class="${k === tab ? "on" : ""}">${n}</button>`)}</div>
    <div class="card" id="pane"></div>`);
  const draw = () => { show($("#pane"), body()); const sq = $("#sq"); if (sq) { sq.oninput = () => { q = sq.value.toLowerCase(); const p = sq.selectionStart; draw(); const n = $("#sq"); n.focus(); n.setSelectionRange(p, p); }; $("#sg").onchange = e => { grp = e.target.value; draw(); }; } };
  $("#tabs").onclick = e => { if (!e.target.dataset.t) return; tab = e.target.dataset.t; $("#tabs .on").classList.remove("on"); e.target.classList.add("on"); draw(); };
  draw();
};

V.proposals = async () => {
  show(view, html`<h2 class="page">Proposal submission</h2><p class="lead">Write your research proposal. The AI assistant scores completeness as you type and shows related hub data. Save a draft, then submit it for review by the Scientific Coordinator and Team Leader.</p>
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
  const colr = c.score >= 85 ? "var(--ok)" : c.score >= 60 ? "var(--orange)" : "var(--red)";
  return html`<h4>AI proposal check</h4><div class="row"><div class="ring" style="--p:${c.score};--c:${colr}"><span>${c.score}</span></div><div><b>${c.level}</b><br><span class="note">completeness score out of 100</span></div></div>
  ${c.flags.map(x => html`<p class="warn">${x}</p>`)}
  ${c.gaps.length ? html`<p style="margin:12px 0 2px"><b>To improve</b></p><ul>${c.gaps.map(g => html`<li>${g}</li>`)}</ul>` : html`<p class="ok">All sections look complete.</p>`}
  ${c.suggested_analyses.length ? html`<p style="margin:10px 0 2px"><b>Analyses that fit</b></p>${c.suggested_analyses.map(a => html`<span class="pill">${a.name}</span>`)}` : ""}
  ${c.related.length ? html`<p style="margin:10px 0 2px"><b>Related hub data</b></p><ul>${c.related.map(r => html`<li>${r.title} <span class="note">(${r.kind})</span></li>`)}</ul>` : ""}`;
}

V.track = async () => {
  show(view, html`<h2 class="page">Track your request or proposal</h2><p class="lead">Enter the reference you received and your UMT email.</p>
  <div class="grid g2"><div class="card"><form class="f" id="tf"><label>Reference<input name="ref" required placeholder="REQ-XXXXXX or PRP-XXXXXX"></label><label>UMT email<input name="email" type="email" required></label>
  <div class="full row"><button class="btn">Check status</button><span class="note" id="tmsg"></span></div></form></div><div id="tres"></div></div>`);
  $("#tf").onsubmit = async e => {
    e.preventDefault(); const d = Object.fromEntries(new FormData($("#tf"))); const pro = d.ref.toUpperCase().startsWith("PRP");
    try {
      const r = await api(pro ? "/api/proposals/track" : "/api/requests/track", d); $("#tmsg").textContent = "";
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
  <p class="lead">Moving a request to "running" only records the decision. Running analyses on rack stays a separate step that Ibrahim approves.</p>
  <div class="card"><h3>Analysis requests (${Q.requests.length})</h3><div class="row" style="margin-bottom:8px"><input id="note" placeholder="Optional note for the student" style="flex:1"></div>
  <table><thead><tr><th>Ref</th><th>Student</th><th>Analysis / data</th><th>Summary</th><th>AI flags</th><th>Status</th><th>Action</th></tr></thead><tbody>${Q.requests.map(r => { const a = JSON.parse(r.ai_json || "{}"); return html`<tr><td><b>${r.ref}</b><br><span class="note">${r.created.slice(0, 10)}</span></td><td>${r.name}<br><span class="note">${r.email}<br>sup: ${r.supervisor || "-"}</span></td>
    <td>${r.analysis}<br><span class="note">${r.data_type}</span></td><td style="max-width:280px">${r.summary}</td><td class="note">${(a.missing || []).length} missing${(a.flags || []).length ? html`<br><b class="err">${a.flags.length} flag</b>` : ""}</td><td>${stat(r.status)}</td>${act("requests", r, RFLOW)}</tr>`; })}</tbody></table>${Q.requests.length ? "" : html`<p class="note">No requests yet.</p>`}</div>
  <div class="card" style="margin-top:18px"><h3>Proposals (${Q.proposals.length})</h3><table><thead><tr><th>Ref</th><th>Student</th><th>Title</th><th>AI score</th><th>Status</th><th>Action</th></tr></thead><tbody>${Q.proposals.map(r => { const c = JSON.parse(r.ai_json || "{}"); return html`<tr><td><b>${r.ref}</b></td><td>${r.name}<br><span class="note">${r.email}</span></td><td style="max-width:320px">${r.title}<br><span class="note">${r.aims.slice(0, 160)}</span></td><td>${c.score ?? ""}</td><td>${stat(r.status)}</td>${act("proposals", r, PFLOW)}</tr>`; })}</tbody></table>${Q.proposals.length ? "" : html`<p class="note">No submitted proposals yet.</p>`}</div>
  <div class="card" style="margin-top:18px"><h3>Recent activity</h3><ul class="steps">${Q.events.map(e => html`<li><span>${e.kind} · ${e.ref}</span><span class="note">${e.ts.slice(0, 16).replace("T", " ")} · ${e.actor}</span></li>`)}</ul></div>`);
  $("#lo").onclick = () => { sessionStorage.removeItem("umt-token"); route(); };
  view.onclick = async e => { const b = e.target.closest("[data-ref]"); if (!b) return; try { await api(`/api/admin/${b.dataset.kind}/${b.dataset.ref}/status`, { status: b.dataset.s, note: $("#note").value }, { "X-Admin-Token": tok }); route(); } catch (x) { alert(x.message); } };
};

/* ---------- router ---------- */
async function route() {
  const r = (location.hash.replace(/^#\/?/, "") || "").split("/")[0];
  document.querySelectorAll("#nav a").forEach(a => a.classList.toggle("on", a.dataset.r === r));
  if (!(r in V)) return show(view, html`<div class="card"><h3>Not found</h3><a href="#/">Back to the overview</a></div>`);
  view.onclick = null; skeleton();
  try { await V[r](); } catch (e) { show(view, html`<div class="card"><h3>Something went wrong</h3><p class="err">${e.message}</p></div>`); }
  scrollTo(0, 0);
}
addEventListener("hashchange", route); route();
