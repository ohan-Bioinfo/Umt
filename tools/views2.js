/* ---------- v2: WhatsApp, news, map, grants, ongoing, data submission ---------- */
let WA = ""; // SEATRU WhatsApp number (digits) from the server; empty = WhatsApp opens its own contact chooser
const waLink = text => `https://wa.me/${WA}?text=${encodeURIComponent(text)}`;
const waShare = text => `https://wa.me/?text=${encodeURIComponent(text)}`; // never uses SEATRU's number
const waBtn = (label, text) => html`<a class="btn wa" href="${waLink(text)}" target="_blank" rel="noopener">💬 ${label}</a>`;
const fmtTime = ts => ts ? new Date(ts * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "";

V.news = async () => {
  let scope = "global";
  show(view, html`<h2 class="page">Research news</h2><p class="lead">Sea turtle research from around the world and from Malaysia. Papers come from PubMed, headlines from public news feeds. Automatic results, not vetted by SEATRU.</p>
    <div class="tabs" id="nt"><button class="on" data-s="global">🌍 Global</button><button data-s="malaysia">🇲🇾 Malaysia</button></div><div id="nbody"></div>`);
  const badge = f => f.status === "fresh" ? html`<span class="st done">updated ${fmtTime(f.fetched)}</span>` : f.status === "stale" ? html`<span class="st under_review">saved copy from ${fmtTime(f.fetched)}</span>` : html`<span class="st rejected">feed unavailable</span>`;
  const list = (f, kind) => f.items.length ? html`<ul class="steps news">${f.items.map(i => html`<li style="display:block"><a href="${i.url}" target="_blank" rel="noopener"><b>${i.title}</b></a><br>
      <span class="note">${i.source}${i.authors ? " · " + i.authors : ""} · ${i.date}${i.doi ? html` · <a href="https://doi.org/${i.doi}" target="_blank" rel="noopener">doi</a>` : ""}</span>
      <a class="note" href="${waShare(i.title + " " + i.url)}" target="_blank" rel="noopener" title="Share on WhatsApp"> · 💬 share</a></li>`)}</ul>`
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

V.map = async () => {
  const [M, G] = await Promise.all([fetch("/static/my_map.json").then(r => r.json()), api("/api/map")]);
  const px = (lon, lat) => [(lon - M.bbox[0]) * 100, (M.bbox[3] - lat) * 100];
  const pts = [...G.sites.map(s => ({ ...s, label: s.name, type: s.kind })), ...G.submissions.map(s => ({ name: `Sample ${s.sample_id}`, label: `Sample ${s.sample_id}`, type: "submission", lat: s.lat, lon: s.lon, note: `${s.species} · ${s.site} · ${s.data_type} · collected ${s.collected}`, source: "approved data submission" }))];
  const KIND = { umt: ["SEATRU genome sites", "var(--purple)"], literature: ["Literature locality", "var(--orange)"], analysis: ["Analysis region", "var(--grey)"], submission: ["Submitted data", "var(--red)"] };
  const views = { all: "300 150 2100 800", pen: "300 240 650 640", bor: "1280 190 1100 700" };
  const dots = pts.map((p, i) => { const [x, y] = px(p.lon, p.lat); return html`<g class="mk" data-i="${i}" tabindex="0" role="button" aria-label="${p.label}"><circle cx="${x}" cy="${y}" r="20" fill="${KIND[p.type][1]}" opacity=".25"/><circle cx="${x}" cy="${y}" r="12" fill="${KIND[p.type][1]}" stroke="#fff" stroke-width="4"/><text x="${x}" y="${y + 5}" text-anchor="middle" class="mkn">${i + 1}</text></g>`; });
  show(view, html`<h2 class="page">Malaysia map</h2><p class="lead">Where the hub's genomes were collected and related localities. ${G.note}</p>
    <div class="tabs" id="mv"><button class="on" data-v="all">All Malaysia</button><button data-v="pen">Peninsular</button><button data-v="bor">Borneo</button></div>
    <div class="grid g2" style="grid-template-columns:1.7fr 1fr"><div class="card" style="padding:10px"><svg id="msvg" viewBox="${views.all}" role="img" aria-label="Map of Malaysia with sampling sites" style="width:100%;height:auto;display:block">
      ${M.countries.filter(c => c.iso !== "MYS").map(c => html`<path d="${c.path}" class="land"/>`)}${M.countries.filter(c => c.iso === "MYS").map(c => html`<path d="${c.path}" class="my"/>`)}${dots}</svg></div>
      <div class="card"><h3>Places</h3><ol class="places" id="places">${pts.map((p, i) => html`<li data-i="${i}" tabindex="0"><span class="pdot" style="background:${KIND[p.type][1]}"></span><div><b>${p.label}</b>${p.samples != null ? html` <span class="st">${p.samples} genomes</span>` : ""}<br><span class="note">${p.note}</span><br><span class="note">Source: ${p.source}</span></div></li>`)}</ol>
      <div class="note">${Object.values(KIND).map(([n, c]) => html`<span class="pdot" style="background:${c}"></span>${n} &nbsp;`)}</div>
      <p style="margin-top:12px"><a class="btn alt sm" href="#/submit">Submit your sample data</a> ${waBtn("Ask about a site", "Hello SEATRU, I have a question about sampling sites on the hub map.")}</p></div></div>
    <p class="note" style="margin-top:10px">Outlines: Natural Earth via datasets/geo-countries, simplified. Coordinates looked up with OpenStreetMap and rounded to about 10 km.</p>`);
  $("#mv").onclick = e => { const v = e.target.dataset.v; if (!v) return; $("#mv .on").classList.remove("on"); e.target.classList.add("on"); $("#msvg").setAttribute("viewBox", views[v]); };
  const pick = i => { document.querySelectorAll("#places li").forEach(li => li.classList.toggle("sel", li.dataset.i === String(i))); document.querySelectorAll(".mk").forEach(m => m.classList.toggle("sel", m.dataset.i === String(i))); };
  view.onclick = e => { const t = e.target.closest("[data-i]"); if (t) pick(t.dataset.i); };
  view.onkeydown = e => { if (e.key === "Enter") { const t = e.target.closest("[data-i]"); if (t) pick(t.dataset.i); } };
};

V.grants = async () => {
  const G = await api("/api/grants"); let sc = "";
  const cards = () => html`${G.items.filter(g => !sc || g.scope === sc).map(g => html`<div class="card acard"><div class="row"><h4 style="flex:1">${g.name}</h4><span class="pill">${g.scope === "malaysia" ? "🇲🇾 Malaysia" : "🌍 Global"}</span></div>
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
    <div class="grid g2"><div class="card"><h3>Green turtle genomes · ${done} of ${O.pipeline.length} steps done</h3>
      <div class="bar2" style="height:12px;margin-bottom:12px"><i style="width:${100 * done / O.pipeline.length}%;background:var(--purple)"></i></div>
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

