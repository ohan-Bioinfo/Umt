import json
import re

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def cl(tmp_path, monkeypatch):
    monkeypatch.delenv("UMT_WHATSAPP", raising=False)
    return TestClient(create_app(tmp_path, llm=None, rate=1000, news_fetch={"papers": lambda s: [], "headlines": lambda s: []}))


def test_only_malaysia_related_bioprojects(cl):
    r = cl.get("/api/public").json()
    assert {x["accession"] for x in r["items"]} == {"PRJEB123522", "PRJNA1312993", "PRJEB104518"}
    assert all(x["own"] or "Malaysia" in x["countries"] for x in r["items"])
    assert [x["accession"] for x in r["items"] if x["own"]] == ["PRJEB123522"]
    assert "Malaysia-related" in r["note"]


@pytest.mark.parametrize("acc", ["PRJNA1235207", "PRJDB9358", "PRJNA1491560", "PRJNA449022", "PRJNA1008619"])
def test_non_malaysian_projects_are_excluded_everywhere(cl, acc):
    blob = json.dumps(cl.get("/api/public").json()) + json.dumps(cl.get("/api/map").json()) + cl.get("/api/export/public.csv").text
    assert acc not in blob
    assert cl.get(f"/api/public?q={acc}").json()["items"] == []


def test_no_foreign_places_in_public_data_or_map(cl):
    blob = json.dumps(cl.get("/api/public").json()) + json.dumps(cl.get("/api/map").json())
    for word in ("Singapore", "Guam", "Samoa", "Marshall", "Pacific Ocean", "Palestine", "USA"):
        assert word not in blob, word


def test_map_sites_and_annotations(cl):
    m = cl.get("/api/map").json()
    by = {s["name"]: s for s in m["sites"]}
    assert len(by) == 4 and not any(s["kind"] == "public" for s in m["sites"])
    red = by["Chagar Hutang, Pulau Redang"]["records"]
    assert [r["accession"] for r in red] == ["PRJEB123522", "PRJNA1312993"]
    assert "ERR17696294" in red[0]["detail"] and "CH1_W" in red[0]["detail"]
    assert "Ab-NormS2" in red[1]["detail"] and "SRR35200279" in red[1]["detail"] and "CH-NORMS1" in red[1]["detail"] and "SRR35200280" in red[1]["detail"]
    rantau = by["TCIC, Rantau Abang"]["records"]
    assert len(rantau) == 1 and rantau[0]["detail"].startswith("4 runs")
    assert len(m["unplaced"]) == 8 and {r["accession"] for r in m["unplaced"]} >= {"PRJEB104518", "MF109839", "KX057741"}
    assert m["public"] == dict(studies=3, runs=10, malaysia_linked=3, rows=3)


def test_same_sample_name_is_noted_but_no_place_invented(cl):
    un = {r["accession"]: r for r in cl.get("/api/map").json()["unplaced"]}
    d = un["PRJEB104518"]["detail"]
    assert "no place given" in d and "does not say whether it is the same animal" in d
    for r in un.values():
        assert "no place given" in r["detail"]


def test_every_record_is_sourced_and_dated(cl):
    recs = cl.get("/api/public").json()["records"]
    assert len(recs) == 9
    for r in recs:
        assert r["url"].startswith("https://") and r["verified"] == "2027-01-01" and r["accession"] in r["url"]


def test_no_personal_names_in_public_data(cl):
    blob = json.dumps(cl.get("/api/public").json()) + json.dumps(cl.get("/api/map").json())
    assert "Juanita" not in blob and "collected_by" not in blob


def test_csv_export(cl):
    t = cl.get("/api/export/public.csv").text.splitlines()
    assert t[0].startswith("accession,own,strategy") and len(t) == 4


def test_ai_answers_public_data_with_citations(cl):
    a = cl.post("/api/ask", json=dict(q="Which public BioProjects come from Malaysia?")).json()
    assert a["mode"] == "extract" and {c["kind"] for c in a["citations"]} & {"public_study", "public_record"}
    assert re.search(r"PRJNA1312993|PRJEB104518", a["answer"])


def test_ai_does_not_know_pacific_projects(cl):
    a = cl.post("/api/ask", json=dict(q="Tell me about PRJDB9358 MIG-seq North Pacific")).json()
    assert "PRJDB9358" not in " ".join(c["title"] for c in a["citations"])


def test_reseed_purges_stale_rows_from_an_existing_database(tmp_path):
    """Production already holds the earlier 26-BioProject build and a Singapore site: a reseed must remove them."""
    from app import db
    from conftest import ROOT
    c = db.connect(tmp_path / "t.db"); db.init(c)
    c.execute("INSERT INTO public_studies VALUES('PRJDB9358',0,'WGS',206,206,2.2,'Pacific Ocean (206)','old','u',0,0)")
    c.execute("INSERT INTO public_records VALUES('PRJNA1491560','Singapore (public records)','BioProject','old','d','u','2027-01-01')")
    c.execute("INSERT INTO sites(name,kind,lat,lon,note,source) VALUES('Singapore (public records)','public',1.3,103.8,'n','s')")
    c.commit()
    db.seed(c, ROOT / "data" / "turtle_snapshot.json"); db.seed_public(c, ROOT / "data" / "public_data.json")
    db.seed(c, ROOT / "data" / "turtle_snapshot.json"); db.seed_public(c, ROOT / "data" / "public_data.json")  # idempotent
    assert c.execute("SELECT COUNT(*) FROM public_studies").fetchone()[0] == 3 and c.execute("SELECT COUNT(*) FROM public_records").fetchone()[0] == 9
    assert c.execute("SELECT COUNT(*) FROM public_studies WHERE accession='PRJDB9358'").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM sites WHERE name LIKE 'Singapore%' OR kind='public'").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM sites").fetchone()[0] == 4
