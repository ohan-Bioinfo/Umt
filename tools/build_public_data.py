"""Build data/public_data.json from the rack public-data inventory (metadata only) plus NCBI summaries.

Usage: python3 tools/build_public_data.py <dir with ena_studies.tsv ena_runs.tsv genbank_mito.tsv public_mitogenomes.tsv ncbi.json>
Source on rack (read-only): Chelonia-mydas_UMT/results/Iter-1/manuscript/public_data/ (inventory 2026-12-30).
Malaysia- and Singapore-linked accessions were re-checked against ENA and NCBI on 2027-01-01 (see VERIFIED).
Personal names in records (e.g. collectors) are deliberately dropped.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

D = Path(sys.argv[1])
VERIFIED = "2027-01-01"


def rows(name):
    return list(csv.DictReader(open(D / name, newline=""), delimiter="\t"))


def ena(acc):
    return f"https://www.ebi.ac.uk/ena/browser/view/{acc}"


def nuc(acc):
    return f"https://www.ncbi.nlm.nih.gov/nuccore/{acc}"


studies, runs, gb, mito = rows("ena_studies.tsv"), rows("ena_runs.tsv"), rows("genbank_mito.tsv"), rows("public_mitogenomes.tsv")
_raw = json.load(open(D / "ncbi.json"))["result"]
ncbi = {v["accessionversion"]: v for k, v in _raw.items() if k != "uids"}
sub = lambda r, key: dict(zip(r["subtype"].split("|"), r["subname"].split("|"))).get(key, "")

out_studies = []
for s in studies:
    c = s["countries"]
    out_studies.append(dict(accession=s["study"], own=bool(s["own_data"]), strategy=s["strategy"], runs=int(s["runs"]), samples=int(s["samples"]), gb=float(s["gb"]),
                            countries=c, title=s["title"].strip(), url=ena(s["study"]), malaysia="Malaysia" in c, singapore="Singapore" in c))

records = [
    dict(place="Chagar Hutang, Pulau Redang", kind="BioProject", accession="PRJNA1312993", title="Chelonia mydas raw sequence reads",
         detail="2 WGS runs (SRR35200279, SRR35200280), Illumina NovaSeq 6000. Record location: Malaysia: Chagar Hutang, Redang Island.", url=ena("PRJNA1312993"), verified=VERIFIED),
    dict(place="Malaysia (place not stated)", kind="BioProject", accession="PRJEB104518", title="Whole-genome sequencing of Chelonia mydas individual CH-NORMS1",
         detail="2 WGS runs, 1 sample, Illumina NovaSeq 6000. Record country: Malaysia; no place given.", url=ena("PRJEB104518"), verified=VERIFIED),
    dict(place="Singapore (public records)", kind="BioProject", accession="PRJNA1491560", title="Scutavirus chelonidalpha5 detection from Singapore sea turtle host whole genome sequencing data",
         detail="4 WGS runs, Illumina HiSeq X Ten. Includes runs from another species (Eretmochelys imbricata).", url=ena("PRJNA1491560"), verified=VERIFIED),
]
for r in gb:
    if r["country"] == "Malaysia" and r["set"] == "control_region":
        n = ncbi[r["accession"]]
        col = sub(n, "collection_date")
        records.append(dict(place="Malaysia (place not stated)", kind="GenBank", accession=r["accession"].split(".")[0], title=f"Chelonia mydas control region, haplotype {sub(n, 'haplotype')}",
                            detail=f"{n['slen']} bp, haplotype {sub(n, 'haplotype')}" + (f", collected {col}" if col else "") + ". Record country: Malaysia; no place given.", url=nuc(r["accession"]), verified=VERIFIED))
for r in mito:
    if r["country"] == "Singapore":
        n = ncbi[r["accession"]]
        records.append(dict(place="Singapore (public records)", kind="GenBank", accession=r["accession"].split(".")[0], title="Chelonia mydas mitochondrion, partial genome",
                            detail=f"{n['slen']} bp, {sub(n, 'tissue_type')} sample, collected {sub(n, 'collection_date')}.", url=nuc(r["accession"]), verified=VERIFIED))

res = dict(generated=VERIFIED, source="rack: Chelonia-mydas_UMT/results/Iter-1/manuscript/public_data (metadata inventory 2026-12-30); Malaysia and Singapore records re-checked against ENA and NCBI on " + VERIFIED,
           totals=dict(ena_studies=len({x["study"] for x in studies}), ena_study_rows=len(studies), ena_runs=len(runs), genbank_control_region=sum(1 for r in gb if r["set"] == "control_region"), genbank_malaysia=sum(1 for r in gb if r["country"] == "Malaysia"),
                       public_mitogenomes=len(mito), countries=sorted({c.split(" (")[0] for s in studies for c in s["countries"].split("; ") if c and c != "not given"})),
           studies=out_studies, records=records)
Path(__file__).resolve().parents[1].joinpath("data/public_data.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(res["totals"]["ena_studies"], "studies;", len(records), "place records;", Counter(x["place"] for x in records))
