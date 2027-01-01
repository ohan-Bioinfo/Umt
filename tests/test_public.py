import json
import re

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def cl(tmp_path, monkeypatch):
    monkeypatch.delenv("UMT_WHATSAPP", raising=False)
    return TestClient(create_app(tmp_path, llm=None, rate=1000, news_fetch={"papers": lambda s: [], "headlines": lambda s: []}))


def test_public_studies_seeded(cl):
    r = cl.get("/api/public").json()
    assert len(r["items"]) == 28 and len({x["accession"] for x in r["items"]}) == 26   # 26 BioProjects, 28 study x library-type rows
    assert all(x["url"].startswith("https://www.ebi.ac.uk/ena/browser/view/") for x in r["items"])
    assert sum(x["runs"] for x in r["items"]) == 2141
    assert "not copies" in r["note"]


def test_malaysia_filter_lists_our_and_linked_projects(cl):
    acc = {x["accession"] for x in cl.get("/api/public?scope=malaysia").json()["items"]}
    assert {"PRJEB123522", "PRJNA1312993", "PRJEB104518", "PRJNA1491560"} <= acc
    assert len(acc) == 4
    ours = [x for x in cl.get("/api/public").json()["items"] if x["own"]]
    assert [x["accession"] for x in ours] == ["PRJEB123522"]


def test_search(cl):
    assert {x["accession"] for x in cl.get("/api/public?q=palestine").json()["items"]} >= {"PRJNA1145648"}


def test_map_annotations(cl):
    m = cl.get("/api/map").json()
    by = {s["name"]: s for s in m["sites"]}
    red = by["Chagar Hutang, Pulau Redang"]["records"]
    accs = [r["accession"] for r in red]
    assert accs[0] == "PRJEB123522" and "PRJNA1312993" in accs
    assert "ERR17696294" in red[0]["detail"] and "CH1_W" in red[0]["detail"]          # wild runs at Redang
    rantau = by["TCIC, Rantau Abang"]["records"]
    assert len(rantau) == 1 and rantau[0]["detail"].startswith("4 runs")                 # 4 captive runs, no public extras
    sg = by["Singapore (public records)"]
    assert sg["kind"] == "public" and {r["accession"] for r in sg["records"]} == {"PRJNA1491560", "PZ323048", "PZ323049", "PZ323050"}
    assert len(m["unplaced"]) == 8 and {r["accession"] for r in m["unplaced"]} >= {"PRJEB104518", "MF109839", "KX057741"}
    assert m["public"]["studies"] == 26 and m["public"]["rows"] == 28 and m["public"]["malaysia_linked"] == 3


def test_every_record_is_sourced_and_dated(cl):
    recs = cl.get("/api/public").json()["records"]
    assert len(recs) == 13
    for r in recs:
        assert r["url"].startswith("https://") and r["verified"] == "2027-01-01" and r["accession"] in r["url"]


def test_no_personal_names_in_public_data(cl):
    blob = json.dumps(cl.get("/api/public").json()) + json.dumps(cl.get("/api/map").json())
    assert "Juanita" not in blob and "collected_by" not in blob


def test_no_place_invented_for_country_level_records(cl):
    for r in cl.get("/api/map").json()["unplaced"]:
        assert "no place given" in r["detail"]


def test_csv_export(cl):
    t = cl.get("/api/export/public.csv").text.splitlines()
    assert t[0].startswith("accession,own,strategy") and len(t) == 29


def test_ai_answers_public_data_with_citations(cl):
    a = cl.post("/api/ask", json=dict(q="Which public BioProjects come from Malaysia?")).json()
    kinds = {c["kind"] for c in a["citations"]}
    assert a["mode"] == "extract" and kinds & {"public_study", "public_record"}
    assert re.search(r"PRJNA1312993|PRJEB104518", a["answer"])


def test_ai_does_not_invent_unknown_accession(cl):
    a = cl.post("/api/ask", json=dict(q="What is in PRJNA999999999?")).json()
    assert "PRJNA999999999" not in " ".join(c["title"] for c in a["citations"])


def test_seed_public_idempotent(tmp_path):
    from app import db
    from conftest import ROOT
    c = db.connect(tmp_path / "t.db"); db.init(c)
    db.seed_public(c, ROOT / "data" / "public_data.json"); db.seed_public(c, ROOT / "data" / "public_data.json")
    assert c.execute("SELECT COUNT(*) FROM public_studies").fetchone()[0] == 28 and c.execute("SELECT COUNT(*) FROM public_records").fetchone()[0] == 13
