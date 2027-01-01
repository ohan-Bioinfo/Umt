"""Grounded AI layer. Everything here answers only from the hub database.

- retrieve(): TF-IDF search over facts, samples, literature, analyses, pipeline and datasets.
- answer(): cited answer; refuses clinical questions; says "not in the hub data" instead of guessing.
  A local model may rephrase the retrieved text (llm=callable); any failure falls back to the extract.
- triage(): suggests an analysis for a request and lists what is missing.
- check_proposal(): completeness score and gaps for a proposal.
"""
import json
import math
import re
from collections import Counter

STOP = set("a an the of and or to in on for with is are was were be been what which who how do does did it its this that these those "
           "from by at as about into than then there their our your you we i me my can could would should will shall may might have has had "
           "not no yes any all some more most much many such per via tell show give explain please".split())
# Query-side and doc-side synonyms (lowercase, stemmed form of the key word -> extra words)
SYN = {
    "het": "heterozygosity diversity", "froh": "inbreeding roh runs homozygosity", "roh": "inbreeding froh homozygosity",
    "psmc": "demographic history population size", "inbreeding": "froh roh homozygosity", "diversity": "heterozygosity variation",
    "depth": "coverage", "coverage": "depth", "snps": "variants snp", "snp": "variants snps", "ena": "accession reads download",
    "download": "ena accession reads", "accession": "ena reads", "unrelated": "kinship king relatedness pairs",
    "relatedness": "kinship king pairs unrelated", "virus": "viral herpesvirus", "viral": "virus herpesvirus",
    "inbred": "inbreeding froh roh", "captive": "tcic rantau abang", "wild": "redang chagar hutang nesting", "instrument": "sequencer illumina novaseq",
    "sequencer": "instrument illumina novaseq", "permit": "ethics approval",
}
CLINICAL = re.compile(r"\b(diagnos\w*|treat\w*|cure|medicin\w*|prescri\w*|clinical\w*|veterinar\w*|sick|ill|disease therapy|symptom\w*|dose|patient\w*)\b", re.I)
PERSONAL = re.compile(r"\b(patient\w*|owner|personal data|passport|ic number|identity card|phone number|human subjects?)\b", re.I)
PRICE = re.compile(r"\b(cost\w*|price\w*|pricing|fee\w*|ringgit|myr|rm|usd|quote|quotation|how long|turnaround|deadline)\b", re.I)
THRESH = 0.10


def _tok(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", (text or "").lower()):
        if len(w) < 2 or w in STOP:
            continue
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


def _expand(tokens):
    extra = []
    for t in tokens:
        extra += _tok(SYN.get(t, ""))
    return tokens + extra


FACT_INFO = {
    "het_pct": ("Genome-wide heterozygosity (%)", "heterozygosity diversity percent genetic"),
    "froh_wild_pct": ("Inbreeding F-ROH, wild turtles (%)", "inbreeding inbred froh roh homozygosity wild"),
    "froh_captive_pct": ("Inbreeding F-ROH, captive turtles (%)", "inbreeding inbred froh roh homozygosity captive"),
    "depth_dedup": ("Sequencing depth, duplicates removed (x)", "depth coverage sequencing"),
    "depth_raw": ("Sequencing depth, raw (x)", "depth coverage sequencing"),
    "psmc_peak_kya": ("PSMC effective population size peak (thousand years ago)", "psmc demographic history population size peak"),
    "pairs_unrelated": ("Sample pairs unrelated", "relatedness kinship unrelated pairs"),
    "n_pairs": ("Sample pairs compared", "relatedness kinship pairs"),
    "king_max": ("Highest KING kinship coefficient", "relatedness kinship king"),
    "snps_both_M": ("SNPs called by both callers (millions)", "snps variants called"),
    "instrument": ("Sequencing instrument", "sequencer illumina novaseq platform"),
    "ena_bioproject": ("ENA BioProject", "ena accession bioproject public reads download"),
    "ena_runs": ("ENA run accessions", "ena accession runs public reads download"),
    "wild_site": ("Wild sampling site", "wild site location redang nesting"),
    "captive_site": ("Captive sampling site", "captive site location tcic rantau abang"),
    "n_samples": ("Number of genomes", "samples genomes number sequenced"),
    "viral_pairs_total": ("Viral read pairs found", "virus viral herpesvirus screening"),
    "zip_confirmed_viral_total": ("Confirmed viral reads", "virus viral screening confirmed"),
    "collected_by": ("Samples collected by", "collector team unit seatru"),
    "collection_date": ("Collection dates", "collected date year"),
    "tissue": ("Tissue sampled", "tissue blood"),
    "sex_all": ("Sex of all animals", "sex female"),
    "titv": ("Transition/transversion ratio", "quality titv"),
    "lof_syn_ratio": ("Loss-of-function to synonymous ratio", "lof loss function mutation load"),
}


def _label(key):
    return FACT_INFO.get(key, (key.replace("_", " "), ""))[0]


def _extra(key):
    return FACT_INFO.get(key, ("", ""))[1]


def corpus(conn):
    docs = []
    facts = {r["key"]: r for r in conn.execute("SELECT * FROM facts")}
    done = set()
    for k, r in facts.items():
        if k in done:
            continue
        val = json.loads(r["value"])
        base = k[:-4] if k.endswith(("_min", "_max")) else None
        if base and base + "_min" in facts and base + "_max" in facts:
            lo, hi = json.loads(facts[base + "_min"]["value"]), json.loads(facts[base + "_max"]["value"])
            done |= {base + "_min", base + "_max"}
            title, text, ex = _label(base), (f"{lo}" if lo == hi else f"{lo} to {hi}"), _extra(base)
            docs.append(dict(kind="fact", title=title, text=text, source=r["source"], derivation=r["derivation"], body=f"{title} {ex} {text}"))
            continue
        else:
            title, text, ex = _label(k), str(val), _extra(k)
        docs.append(dict(kind="fact", title=title, text=text, source=r["source"], derivation=r["derivation"], body=f"{title} {ex} {text}"))
    for s in conn.execute("SELECT * FROM samples"):
        txt = (f"{s['sample']} {s['group_label']}: depth {s['depth_x']}x, heterozygosity {s['het_pct']} %, F-ROH {s['froh_pct']} %, "
               f"control region haplotype {s['cr_haplotype']}, ENA run {s['ena_run']}")
        docs.append(dict(kind="sample", title=s["sample"], text=txt, source="samples table (rack snapshot)", derivation="", body=f"sample genome {txt}"))
    for l in conn.execute("SELECT * FROM literature"):
        docs.append(dict(kind="literature", title=l["title"], text=f"{l['authors']} {l['journal']} {l['year']}", source=f"doi:{l['doi']}" if l["doi"] else "literature list",
                         derivation="", body=f"literature paper {l['title']} {l['authors']} {l['journal']}"))
    for a in conn.execute("SELECT * FROM analyses"):
        docs.append(dict(kind="analysis", title=a["name"], text=f"{a['description']} Data: {a['data_types']}. Needs: {a['inputs']}. Output: {a['output']}.",
                         source="analysis catalogue", derivation="", body=f"analysis {a['name']} {a['description']} {a['keywords']} {a['data_types']}"))
    for p in conn.execute("SELECT * FROM pipeline"):
        docs.append(dict(kind="pipeline", title=p["step"], text=f"status: {p['state']}", source="project progress", derivation="", body=f"project progress step {p['step']} {p['state']}"))
    for d in conn.execute("SELECT * FROM datasets"):
        docs.append(dict(kind="dataset", title=f"{d['kind']} {d['accession']}", text=f"{d['title']}. {d['note']}. {d['url']}", source="ENA (public)", derivation="", body=f"dataset accession {d['kind']} {d['accession']} {d['title']} {d['note']}"))
    for g in conn.execute("SELECT * FROM grants"):
        docs.append(dict(kind="grant", title=f"{g['name']} ({g['funder']})", text=f"{g['summary']} Scope: {g['scope']}. See the funder page for deadlines and eligibility: {g['url']}", source=f"funder page, checked {g['verified_on']}",
                         derivation="", body=f"grant funding funder {g['name']} {g['funder']} {g['scope']} {g['focus']} {g['summary']}"))
    for st in conn.execute("SELECT * FROM sites"):
        docs.append(dict(kind="site", title=st["name"], text=f"{st['note']} (about {st['lat']} N, {st['lon']} E, rounded to 0.1 degree)", source=st["source"], derivation="",
                         body=f"map site location where sampling locality {st['name']} {st['note']}"))
    for ps in conn.execute("SELECT * FROM public_studies"):
        docs.append(dict(kind="public_study", title=f"{ps['accession']} ({ps['strategy']})", text=f"{ps['title']}. {ps['runs']} runs, {ps['samples']} samples, {ps['gb']} Gb. Countries: {ps['countries']}. {ps['url']}", source="ENA public record (project inventory 2026-12-30)",
                         derivation="", body=f"public bioproject sra ena study {ps['accession']} {ps['title']} {ps['countries']} {ps['strategy']} {'Malaysia Malaysian' if ps['malaysia'] else ''} {'Singapore' if ps['singapore'] else ''}"))
    for pr in conn.execute("SELECT * FROM public_records"):
        docs.append(dict(kind="public_record", title=f"{pr['kind']} {pr['accession']}", text=f"{pr['title']}. {pr['detail']} Place: {pr['place']}. {pr['url']}", source=f"{pr['kind']} record, checked {pr['verified']}", derivation="",
                         body=f"public bioproject sra genbank record {pr['accession']} {pr['place']} {pr['title']} {pr['detail']} Malaysia Malaysian"))
    for sb in conn.execute("SELECT * FROM submissions WHERE status='approved'"):
        docs.append(dict(kind="submission", title=f"Submitted sample {sb['sample_id']}", text=f"{sb['species']}, {sb['site']}, collected {sb['collected']}, {sb['data_type']}, accession {sb['accession'] or 'none yet'}", source="approved data submission",
                         derivation="", body=f"submitted data sample {sb['sample_id']} {sb['species']} {sb['site']} {sb['data_type']} {sb['accession']}"))
    return docs


def retrieve(conn, q, k=4):
    docs = corpus(conn)
    qt = _expand(_tok(q))
    if not qt:
        return []
    toks = [_tok(d["body"]) for d in docs]
    df = Counter(t for ts in toks for t in set(ts))
    n = len(docs)
    idf = lambda t: math.log(1 + n / (1 + df.get(t, 0)))
    qv = Counter(qt)
    qn = math.sqrt(sum((c * idf(t)) ** 2 for t, c in qv.items())) or 1
    scored = []
    for d, ts in zip(docs, toks):
        tf = Counter(ts)
        if not tf:
            continue
        dn = math.sqrt(sum((c * idf(t)) ** 2 for t, c in tf.items()))
        dot = sum(qc * idf(t) * tf[t] * idf(t) for t, qc in qv.items() if t in tf)
        score = dot / (qn * dn) if dn else 0
        if score >= THRESH:
            scored.append((score, d))
    scored.sort(key=lambda x: -x[0])
    return [dict(d, score=round(s, 3)) for s, d in scored[:k]]


def _cite(h, i):
    return dict(n=i, kind=h["kind"], title=h["title"], source=h["source"])


def answer(conn, q, llm=None):
    q = (q or "").strip()
    if CLINICAL.search(q):
        return dict(mode="declined", answer="I cannot give clinical or veterinary advice. The hub holds research results only. For an animal health question, please contact a veterinarian.", citations=[])
    hits = [] if PRICE.search(q) else retrieve(conn, q)
    if not hits:
        return dict(mode="none", answer="That is not in the hub data, so I will not guess. Try asking about the genomes, heterozygosity, inbreeding, ENA accessions, the analyses on offer or the project progress.", citations=[])
    cites = [_cite(h, i + 1) for i, h in enumerate(hits)]
    lines = []
    for i, h in enumerate(hits, 1):
        t = f"**{h['title']}**: {h['text']}" if h["kind"] != "sample" else f"**{h['title']}**: {h['text'].split(': ', 1)[1]}"
        lines.append(f"- {t} [{i}]")
    extract = "From the hub data:\n" + "\n".join(lines)
    if llm:
        try:
            ctx = "\n".join(f"[{i}] {h['title']}: {h['text']} (source: {h['source']})" for i, h in enumerate(hits, 1))
            out = llm(ctx, q)
            if out and isinstance(out, str) and re.search(r"\[\d\]", out):
                return dict(mode="llm", answer=out.strip(), citations=cites)
        except Exception:
            pass
    return dict(mode="extract", answer=extract, citations=cites)


# ---------- request triage ----------
DATA_TYPES = ["WGS", "Amplicon / 16S", "Sanger traces", "RAD / MIG-seq", "Other"]


def _score_analyses(conn, text, data_type=None):
    qt = set(_expand(_tok(text)))
    res = []
    for a in conn.execute("SELECT * FROM analyses"):
        kw = set(_tok(a["keywords"] + " " + a["name"]))
        ov = len(qt & kw)
        dt = 2 if data_type and data_type in a["data_types"].split(",") else 0
        if ov or dt:
            res.append((ov * 2 + dt, ov, a))
    res.sort(key=lambda x: (-x[0], x[2]["key"]))
    return [(s, ov, a) for s, ov, a in res if ov > 0][:3] or [(s, ov, a) for s, ov, a in res][:2]


def _missing(text, supervisor):
    m = []
    if not re.search(r"\d", text):
        m.append("Number of samples is not stated.")
    if not re.search(r"\b(ena|sra|server|drive|folder|link|http|stored|uploaded|sequenced|raw reads?|fastq|bam|vcf|location|available)\b", text, re.I):
        m.append("Say where the data is (ENA accession, server, drive) or whether it still has to be sequenced.")
    if not re.search(r"\b(permit|ethic\w*|approval|approved|licen[sc]e|protocol)\b", text, re.I):
        m.append("No ethics or sampling permit is mentioned.")
    if len(text.split()) < 15:
        m.append("The aim needs more detail (at least a couple of sentences).")
    if not (supervisor or "").strip():
        m.append("Supervisor is not named.")
    return m


def triage(conn, req):
    text = f"{req.get('analysis','')} {req.get('summary','')}"
    chosen = req.get("analysis") or ""
    ranked = _score_analyses(conn, text, req.get("data_type"))
    suggested = [dict(key=a["key"], name=a["name"], why=(f"matches {ov} keyword(s) in your description" if ov else f"works with {req.get('data_type')} data")) for _, ov, a in ranked]
    warnings = []
    row = conn.execute("SELECT * FROM analyses WHERE key=?", (chosen,)).fetchone()
    if row and req.get("data_type") and req["data_type"] not in row["data_types"].split(","):
        warnings.append(f"{row['name']} normally needs {row['data_types'].replace(',', ' or ')} data; you selected {req['data_type']}.")
    flags = []
    if PERSONAL.search(text):
        flags.append("Mentions personal or human-subject data. The hub holds research data on animals only; remove personal data before submitting.")
    if CLINICAL.search(text):
        flags.append("Looks like a clinical or veterinary question. The hub gives research results only, not diagnosis.")
    return dict(suggested=suggested, missing=_missing(req.get("summary", ""), req.get("supervisor")), warnings=warnings, flags=flags)


# ---------- proposal check ----------
SECTIONS = [("title", "Title", 4), ("aims", "Aims", 30), ("methods", "Methods", 30), ("data_needed", "Data needed", 10), ("timeline", "Timeline", 5)]


def suggest_grants(conn, text, k=3):
    qt = set(_expand(_tok(text)))
    res = []
    for g in conn.execute("SELECT * FROM grants"):
        kw = set(_tok(f"{g['focus']} {g['summary']} {g['scope']}"))
        ov = len(qt & kw)
        if ov:
            res.append((ov, g))
    res.sort(key=lambda x: (-x[0], x[1]["name"]))
    return [dict(name=g["name"], funder=g["funder"], url=g["url"], scope=g["scope"]) for _, g in res[:k]]


def check_proposal(conn, p):
    gaps, parts = [], []
    for key, label, need in SECTIONS:
        n = len((p.get(key) or "").split())
        parts.append(min(1.0, n / need))
        if n == 0:
            gaps.append(f"{label} is empty.")
        elif n < need:
            gaps.append(f"{label} is short ({n} words; aim for at least {need}).")
    score = round(100 * sum(parts) / len(parts))
    full = " ".join(str(p.get(k) or "") for k in ("title", "aims", "methods", "data_needed"))
    if not re.search(r"\b(permit|ethic\w*|approval|licen[sc]e)\b", full + " " + str(p.get("timeline") or ""), re.I):
        gaps.append("No ethics or sampling permit is mentioned.")
        score = max(0, score - 5)
    if not re.search(r"\b(month|week|year|q[1-4]|semester|20\d\d)\b", str(p.get("timeline") or ""), re.I) and p.get("timeline"):
        gaps.append("Timeline has no dates or durations.")
    ranked = _score_analyses(conn, full, None)
    related = [h for h in retrieve(conn, full, 6) if h["kind"] in ("sample", "fact", "dataset", "literature", "pipeline")][:3]
    flags = [f for f in (["Mentions personal or human-subject data; remove it."] if PERSONAL.search(full) else [])]
    level = "ready to submit" if score >= 85 and not flags else "needs work" if score < 60 else "almost there"
    return dict(score=score, level=level, gaps=gaps, flags=flags,
                suggested_analyses=[dict(key=a["key"], name=a["name"]) for _, _, a in ranked], grants=suggest_grants(conn, full),
                related=[dict(kind=h["kind"], title=h["title"], source=h["source"]) for h in related])


def ollama_llm(model, url="http://127.0.0.1:11434", timeout=25):
    """Returns a callable(context, question) -> text, using a local Ollama model."""
    import urllib.request

    def call(ctx, q):
        sysmsg = ("You answer questions about a sea turtle genomics project. Use ONLY the numbered context. Cite sources like [1]. "
                  "If the context does not answer, say it is not in the hub data. Be brief (max 4 sentences). No medical advice.")
        body = json.dumps(dict(model=model, stream=False, options=dict(temperature=0.1, num_predict=250),
                               messages=[dict(role="system", content=sysmsg), dict(role="user", content=f"Context:\n{ctx}\n\nQuestion: {q}")])).encode()
        req = urllib.request.Request(url + "/api/chat", body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())["message"]["content"]
    return call
