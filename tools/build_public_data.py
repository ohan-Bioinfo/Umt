"""Build data/public_data.json from the rack public-data inventory (metadata only) plus NCBI summaries.

Usage: python3 tools/build_public_data.py <dir with ena_studies.tsv ena_runs.tsv genbank_mito.tsv public_mitogenomes.tsv ncbi.json>
Source on rack (read-only): Chelonia-mydas_UMT/results/Iter-1/manuscript/public_data/ (inventory 2026-12-30).
Only Malaysia-related records are kept (scope rule, 2027-01-02); they were re-checked against ENA and NCBI on 2027-01-01 (see VERIFIED).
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


# Scope rule (Ibrahim, 2027-01-02): the hub reflects Malaysia-related data only. Other countries (Pacific, Singapore, ...) are left out.
studies, runs, gb, mito = rows("ena_studies.tsv"), rows("ena_runs.tsv"), rows("genbank_mito.tsv"), rows("public_mitogenomes.tsv")
_raw = json.load(open(D / "ncbi.json"))["result"]
ncbi = {v["accessionversion"]: v for k, v in _raw.items() if k != "uids"}
sub = lambda r, key: dict(zip(r["subtype"].split("|"), r["subname"].split("|"))).get(key, "")

out_studies = []
for s in studies:
    c = s["countries"]
    if not (s["own_data"] or "Malaysia" in c):
        continue
    out_studies.append(dict(accession=s["study"], own=bool(s["own_data"]), strategy=s["strategy"], runs=int(s["runs"]), samples=int(s["samples"]), gb=float(s["gb"]),
                            countries=c, title=s["title"].strip(), url=ena(s["study"]), malaysia="Malaysia" in c))

records = [
    dict(place="Chagar Hutang, Pulau Redang", kind="BioProject", accession="PRJNA1312993", title="Chelonia mydas raw sequence reads",
         detail="2 WGS runs, Illumina NovaSeq 6000: SRR35200279 (sample Ab-NormS2) and SRR35200280 (sample CH-NORMS1). Record location: Malaysia: Chagar Hutang, Redang Island.", url=ena("PRJNA1312993"), verified=VERIFIED),
    dict(place="Malaysia (place not stated)", kind="BioProject", accession="PRJEB104518", title="Whole-genome sequencing of Chelonia mydas individual CH-NORMS1",
         detail="2 WGS runs, 1 sample, Illumina NovaSeq 6000. Record country: Malaysia; no place given. Its sample is named CH-NORMS1, the same name as a sample at Redang in PRJNA1312993; the record itself does not say whether it is the same animal.", url=ena("PRJEB104518"), verified=VERIFIED),
]
for r in gb:
    if r["country"] == "Malaysia" and r["set"] == "control_region":
        n = ncbi[r["accession"]]
        col = sub(n, "collection_date")
        records.append(dict(place="Malaysia (place not stated)", kind="GenBank", accession=r["accession"].split(".")[0], title=f"Chelonia mydas control region, haplotype {sub(n, 'haplotype')}",
                            detail=f"{n['slen']} bp, haplotype {sub(n, 'haplotype')}" + (f", collected {col}" if col else "") + ". Record country: Malaysia; no place given.", url=nuc(r["accession"]), verified=VERIFIED))

res = dict(generated=VERIFIED, scope="Malaysia-related records only", source="rack: Chelonia-mydas_UMT/results/Iter-1/manuscript/public_data (metadata inventory 2026-12-30), filtered to Malaysia; records re-checked against ENA and NCBI on " + VERIFIED,
           totals=dict(ena_studies=len({x["accession"] for x in out_studies}), ena_study_rows=len(out_studies), ena_runs=sum(x["runs"] for x in out_studies), genbank_malaysia=sum(1 for r in gb if r["country"] == "Malaysia" and r["set"] == "control_region"), countries=["Malaysia"]),
           studies=out_studies, records=records)
Path(__file__).resolve().parents[1].joinpath("data/public_data.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(res["totals"]["ena_studies"], "Malaysia-related BioProjects;", len(records), "place records;", Counter(x["place"] for x in records))
