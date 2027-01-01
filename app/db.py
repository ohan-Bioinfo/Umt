"""SQLite layer: schema, seed from the rack snapshot, small helpers."""
import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS species(id INTEGER PRIMARY KEY, name TEXT, latin TEXT UNIQUE, status TEXT, genomes INT, bioproject TEXT);
CREATE TABLE IF NOT EXISTS samples(sample TEXT PRIMARY KEY, grp TEXT, group_label TEXT, ena_run TEXT, weight_kg REAL,
  ccl_cm REAL, depth_x REAL, map_verdict TEXT, het_pct REAL, froh_pct REAL, cr_haplotype TEXT, latin TEXT);
CREATE TABLE IF NOT EXISTS facts(key TEXT PRIMARY KEY, value TEXT, source TEXT, derivation TEXT);
CREATE TABLE IF NOT EXISTS literature(id INTEGER PRIMARY KEY, tier TEXT, year TEXT, authors TEXT, title TEXT, journal TEXT, doi TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS pipeline(id INTEGER PRIMARY KEY, step TEXT UNIQUE, state TEXT);
CREATE TABLE IF NOT EXISTS analyses(key TEXT PRIMARY KEY, name TEXT, description TEXT, data_types TEXT, inputs TEXT, output TEXT, keywords TEXT);
CREATE TABLE IF NOT EXISTS datasets(id INTEGER PRIMARY KEY, kind TEXT, accession TEXT UNIQUE, title TEXT, url TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS requests(ref TEXT PRIMARY KEY, created TEXT, name TEXT, email TEXT, supervisor TEXT, species TEXT,
  data_type TEXT, analysis TEXT, summary TEXT, status TEXT, ai_json TEXT, reviewer_note TEXT);
CREATE TABLE IF NOT EXISTS proposals(ref TEXT PRIMARY KEY, created TEXT, name TEXT, email TEXT, title TEXT, species TEXT,
  aims TEXT, methods TEXT, data_needed TEXT, timeline TEXT, status TEXT, ai_json TEXT, reviewer_note TEXT);
CREATE TABLE IF NOT EXISTS sites(id INTEGER PRIMARY KEY, name TEXT UNIQUE, kind TEXT, lat REAL, lon REAL, note TEXT, source TEXT);
CREATE TABLE IF NOT EXISTS grants(id INTEGER PRIMARY KEY, name TEXT UNIQUE, funder TEXT, scope TEXT, focus TEXT, summary TEXT, url TEXT, verified_on TEXT);
CREATE TABLE IF NOT EXISTS submissions(ref TEXT PRIMARY KEY, created TEXT, name TEXT, email TEXT, sample_id TEXT, species TEXT, site TEXT, collected TEXT,
  data_type TEXT, accession TEXT, storage TEXT, lat REAL, lon REAL, notes TEXT, status TEXT, reviewer_note TEXT);
CREATE TABLE IF NOT EXISTS news_cache(key TEXT PRIMARY KEY, fetched REAL, payload TEXT);
CREATE TABLE IF NOT EXISTS public_studies(accession TEXT, own INT, strategy TEXT, runs INT, samples INT, gb REAL, countries TEXT, title TEXT, url TEXT, malaysia INT, singapore INT, PRIMARY KEY(accession, strategy));
CREATE TABLE IF NOT EXISTS public_records(accession TEXT PRIMARY KEY, place TEXT, kind TEXT, title TEXT, detail TEXT, url TEXT, verified TEXT);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts TEXT, kind TEXT, ref TEXT, actor TEXT, detail TEXT);
"""

ANALYSES = [
    ("mito_tree", "Mitogenome phylogeny", "Place your sequences on a mitogenome tree with public sequences.",
     "WGS,Sanger traces", "Sequences or reads; sampling locality", "Tree (Newick + figure) and method notes",
     "mitogenome mtdna phylogeny tree phylogenetic lineage clade"),
    ("haplotype_id", "Control-region haplotype / species ID", "Assign mtDNA control-region haplotypes or confirm species.",
     "Sanger traces,WGS", "Control-region sequences or reads", "Haplotype table against reference sets",
     "haplotype control region d-loop species identification origin rookery sanger"),
    ("diversity", "Variant calling and diversity", "Call variants and estimate genome-wide heterozygosity.",
     "WGS", "Paired-end reads; reference genome", "VCF summary, heterozygosity per sample",
     "variant snp diversity heterozygosity genetic diversity variation"),
    ("roh", "Runs of homozygosity (inbreeding)", "Estimate the share of the genome in runs of homozygosity (F-ROH).",
     "WGS", "Variant calls for the samples", "F-ROH per sample and ROH length classes",
     "inbreeding roh homozygosity froh captive wild breeding"),
    ("psmc", "Demographic history (PSMC)", "Infer past effective population size from a single genome.",
     "WGS", "High-depth genome per individual", "PSMC curve per individual",
     "demographic history psmc population size bottleneck ancestral ne"),
    ("structure", "Population structure", "Group individuals by ancestry and test differentiation.",
     "RAD / MIG-seq,WGS", "Genotypes for many individuals across sites", "PCA, ancestry plot, Fst table",
     "population structure pca admixture fst differentiation migig rad migseq genetic stock"),
    ("microbiome", "Microbiome profile", "Profile bacterial communities from amplicon data.",
     "Amplicon / 16S", "16S amplicon reads; sample metadata", "Taxonomy tables and diversity plots",
     "microbiome 16s bacteria amplicon community gut cloaca nest"),
    ("viral", "Viral screening of host-depleted reads", "Screen non-host reads for viral sequences (e.g. fibropapilloma-associated herpesvirus).",
     "WGS", "Reads or unmapped reads", "Viral hit table with read support",
     "virus viral herpesvirus chhv5 fibropapilloma screening pathogen"),
    ("identity", "Identity check against public genomes", "Compare your genomes with public genomes to confirm identity.",
     "WGS", "Reads or variant calls", "Identity / relatedness report",
     "identity check public genome relatedness kinship parentage relatedness king"),
]


# Coordinates rounded to 0.1 degree (about 10 km) on purpose: nesting sites are sensitive. Looked up with OpenStreetMap Nominatim on 2027-01-01.
SITES = [
    ("Chagar Hutang, Pulau Redang", "umt", 5.8, 103.0, "Wild nesting site where the wild-group genomes were collected.", "facts: wild_site"),
    ("TCIC, Rantau Abang", "umt", 4.9, 103.4, "Captive site where the captive-group genomes were collected.", "facts: captive_site"),
    ("Mabul Island, Sabah", "literature", 4.2, 118.6, "Locality of a listed paper on chelonid alphaherpesvirus 5 in Malaysian marine turtles.", "literature: doi 10.1007/s11259-026-11645-y"),
    ("Sarawak (region)", "analysis", 2.5, 113.0, "Region used as the comparison origin in analysis C (control region, Redang vs Sarawak). State centre, not a site.", "project progress: step C"),
]
# Verified against each funder's own page on 2027-01-01. Deadlines and amounts are deliberately NOT stated: always check the funder page.
GRANTS = [
    ("MyGRANTS (FRGS, ERGS, PRGS, TRGS, LRGS, RAGS)", "Ministry of Higher Education Malaysia", "malaysia", "research universities fundamental research",
     "One-stop portal for MoHE research grants. Its page lists FRGS, ERGS, PRGS, TRGS, LRGS and RAGS.", "https://www.mohe.gov.my/en/services/research/mygrants"),
    ("Species Conservation Fund grants", "Mohamed bin Zayed Species Conservation Fund", "global", "species conservation animals plants fungi",
     "Targeted grants for individual species conservation, global focus, open to all animals, plants and fungi. Funding rounds are held in January, May and September/October.", "https://www.speciesconservation.org/biodiversity-nature-people/conservation-philanthropy/grants/"),
    ("Small Grants", "The Rufford Foundation", "global", "nature conservation early-career pilot projects",
     "Grant funding for nature conservation programmes and pilot projects, with projects in most developing countries.", "https://www.rufford.org/"),
    ("Save Our Species", "IUCN Save Our Species", "global", "threatened species conservation action",
     "Supports science-based conservation action for threatened species. Check the site for current calls and partnership options.", "https://www.iucnsos.org/"),
    ("Whitley Awards", "Whitley Fund for Nature", "global", "grassroots conservation leaders awards",
     "UK charity funding conservation leaders through the Whitley Awards and longer-term funding, across 84 countries.", "https://whitleyaward.org/"),
]


def connect(path):
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init(conn):
    conn.executescript(SCHEMA)
    conn.commit()


def seed_public(conn, path):
    """Public SRA/BioProject/GenBank metadata (accessions only). Idempotent."""
    d = json.loads(Path(path).read_text())
    # Malaysia-only scope: replace, not merge, so rows from earlier builds (e.g. other countries) disappear from existing databases.
    conn.execute("DELETE FROM public_studies")
    conn.execute("DELETE FROM public_records")
    for s in d["studies"]:
        conn.execute("INSERT OR REPLACE INTO public_studies VALUES(?,?,?,?,?,?,?,?,?,?,?)", (s["accession"], int(s["own"]), s["strategy"], s["runs"], s["samples"], s["gb"], s["countries"], s["title"], s["url"], int(s["malaysia"]), 0))
    for r in d["records"]:
        conn.execute("INSERT OR REPLACE INTO public_records VALUES(?,?,?,?,?,?,?)", (r["accession"], r["place"], r["kind"], r["title"], r["detail"], r["url"], r["verified"]))
    conn.commit()
    return d


def seed(conn, snapshot_path):
    """Idempotent: safe to run at every start. Never touches requests or proposals."""
    d = json.loads(Path(snapshot_path).read_text())
    for s in d["species"]:
        conn.execute("INSERT OR REPLACE INTO species(id,name,latin,status,genomes,bioproject) VALUES((SELECT id FROM species WHERE latin=?),?,?,?,?,?)",
                     (s["latin"], s["name"], s["latin"], s["status"], s["genomes"], s["bioproject"]))
    latin = d["species"][0]["latin"]
    for s in d["samples"]:
        conn.execute("INSERT OR REPLACE INTO samples VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                     (s["sample"], s["group"], s["group_label"], s["ena_run"], s["weight_kg"], s["ccl_cm"], s["depth_x"],
                      s["map_verdict"], s["het_pct"], s["froh_pct"], s["cr_haplotype"], latin))
    for k, v in d["facts"].items():
        conn.execute("INSERT OR REPLACE INTO facts VALUES(?,?,?,?)", (k, json.dumps(v["value"]), v.get("source", ""), v.get("derivation", "")))
    for l in d["literature"]:
        conn.execute("INSERT OR REPLACE INTO literature(id,tier,year,authors,title,journal,doi) VALUES((SELECT id FROM literature WHERE doi=?),?,?,?,?,?,?)",
                     (l.get("doi"), l.get("tier", ""), l.get("year", ""), l.get("authors", ""), l.get("title", ""), l.get("journal", ""), l.get("doi")))
    for p in d["pipeline_status"]:
        conn.execute("INSERT OR REPLACE INTO pipeline(id,step,state) VALUES((SELECT id FROM pipeline WHERE step=?),?,?)", (p["step"], p["step"], p["state"]))
    for a in ANALYSES:
        conn.execute("INSERT OR REPLACE INTO analyses VALUES(?,?,?,?,?,?,?)", a)
    bp = d["headline"] and d["species"][0]["bioproject"]
    conn.execute("INSERT OR REPLACE INTO datasets(id,kind,accession,title,url,note) VALUES((SELECT id FROM datasets WHERE accession=?),?,?,?,?,?)",
                 (bp, "BioProject", bp, "Chelonia mydas UMT whole genomes (6)", f"https://www.ebi.ac.uk/ena/browser/view/{bp}", "Raw reads, open access at ENA"))
    for s in d["samples"]:
        conn.execute("INSERT OR REPLACE INTO datasets(id,kind,accession,title,url,note) VALUES((SELECT id FROM datasets WHERE accession=?),?,?,?,?,?)",
                     (s["ena_run"], "ENA run", s["ena_run"], f"Reads for {s['sample']}", f"https://www.ebi.ac.uk/ena/browser/view/{s['ena_run']}", s["group_label"]))
    conn.execute("DELETE FROM sites WHERE kind='public' OR name LIKE 'Singapore%'")   # hub map is Malaysia-only
    for n, k, la, lo, note, src in SITES:
        conn.execute("INSERT OR REPLACE INTO sites(id,name,kind,lat,lon,note,source) VALUES((SELECT id FROM sites WHERE name=?),?,?,?,?,?,?)", (n, n, k, la, lo, note, src))
    for n, f, sc, fo, su, u in GRANTS:
        conn.execute("INSERT OR REPLACE INTO grants(id,name,funder,scope,focus,summary,url,verified_on) VALUES((SELECT id FROM grants WHERE name=?),?,?,?,?,?,?,?)", (n, n, f, sc, fo, su, u, "2027-01-01"))
    conn.commit()
    conn.execute("INSERT INTO events(ts,kind,ref,actor,detail) SELECT datetime('now'),'seed','-','system',? WHERE NOT EXISTS(SELECT 1 FROM events WHERE kind='seed' AND detail=?)",
                 (d["generated"], d["generated"]))
    conn.commit()
    return d
