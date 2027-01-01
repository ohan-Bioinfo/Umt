import json
import time

import pytest
from fastapi.testclient import TestClient

from app import ai, news
from app.main import create_app

SUB = dict(name="Aina", email="aina@umt.edu.my", sample_id="RD-101", species="Chelonia mydas", site="Pulau Redang", collected="2026-05",
           data_type="WGS", accession="", storage="lab server rack, folder RD101", lat=5.7834, lon=103.0141, notes="blood sample, permit approved")

PAPERS = [dict(title="Population genetics of green turtles in Malaysia", source="J Test", date="2026 Jan", authors="A B", url="https://pubmed.ncbi.nlm.nih.gov/1/", doi="10.1/x")]
HEADS = [dict(title="Scientists track sea turtle nesting", source="Bernama", date="2026-12-01", url="https://example.org/a")]


def ok_fetch(scope):
    return PAPERS


@pytest.fixture()
def cl(tmp_path, monkeypatch):
    monkeypatch.delenv("UMT_WHATSAPP", raising=False)
    app = create_app(tmp_path, llm=None, rate=1000, news_fetch={"papers": ok_fetch, "headlines": lambda s: HEADS})
    c = TestClient(app)
    c.tok = {"X-Admin-Token": app.state.token}
    return c


# ---------- news ----------
def test_news_returns_feeds_and_caches(cl):
    r = cl.get("/api/news?scope=malaysia").json()
    assert r["papers"]["status"] == "fresh" and r["papers"]["items"][0]["title"].startswith("Population")
    assert r["headlines"]["items"][0]["source"] == "Bernama"
    assert cl.get("/api/news?scope=nowhere").status_code == 422


def test_news_failure_is_unavailable_not_invented(tmp_path):
    def boom(s):
        raise TimeoutError()
    c = TestClient(create_app(tmp_path, llm=None, news_fetch={"papers": boom, "headlines": boom}))
    r = c.get("/api/news").json()
    assert r["papers"] == {"status": "unavailable", "items": [], "fetched": None}


def test_news_stale_cache_served_when_feed_fails(tmp_path):
    app = create_app(tmp_path, llm=None, news_fetch={"papers": ok_fetch, "headlines": lambda s: HEADS})
    TestClient(app).get("/api/news")
    app.state.conn.execute("UPDATE news_cache SET fetched=?", (time.time() - 7 * 3600,))
    app.state.conn.commit()

    def boom(s):
        raise TimeoutError()
    r = news.build(app.state.conn, "global", {"papers": boom, "headlines": boom})
    assert r["papers"]["status"] == "stale" and r["papers"]["items"]


def test_headline_filter_and_link_sanitising():
    rss = b"""<rss><channel>
    <item><title>Scientists study sea turtle genetics - Bernama</title><source>Bernama</source><link>https://n.example/1</link><pubDate>Mon, 01 Dec 2026 10:00:00 GMT</pubDate></item>
    <item><title>Best hotel deals by the sea</title><source>Spam</source><link>https://n.example/2</link></item>
    <item><title>Turtle soup recipes</title><source>Food</source><link>https://n.example/3</link></item>
    <item><title>Turtle research hacked</title><source>X</source><link>javascript:alert(1)</link></item>
    </channel></rss>"""
    out = news.fetch_headlines("global", get=lambda u: rss)
    assert [i["title"] for i in out] == ["Scientists study sea turtle genetics"] and out[0]["date"] == "2026-12-01"


def test_feed_with_dtd_rejected():
    with pytest.raises(ValueError):
        news.fetch_headlines("global", get=lambda u: b'<!DOCTYPE x [<!ENTITY a "b">]><rss><channel/></rss>')


def test_pubmed_parser():
    def get(url):
        if "esearch" in url:
            return json.dumps({"esearchresult": {"idlist": ["11"]}}).encode()
        return json.dumps({"result": {"11": {"title": "Green turtle genome.", "fulljournalname": "Mol Ecol", "pubdate": "2026", "authors": [{"name": "A"}] * 4,
                                             "articleids": [{"idtype": "doi", "value": "10.1/abc"}]}}}).encode()
    p = news.fetch_papers("global", get=get)[0]
    assert p["title"] == "Green turtle genome" and p["authors"].endswith("et al.") and p["url"].endswith("/11/")


# ---------- submissions ----------
def test_submission_flow_and_map_privacy(cl):
    r = cl.post("/api/submissions", json=SUB)
    assert r.status_code == 201 and (r.json()["lat"], r.json()["lon"]) == (5.8, 103.0)
    ref = r.json()["ref"]
    assert cl.get("/api/submissions/approved").json()["items"] == []
    assert all(s["sample_id"] != "RD-101" for s in cl.get("/api/map").json()["submissions"])
    assert cl.post(f"/api/admin/submissions/{ref}/status", json=dict(status="approved"), headers=cl.tok).status_code == 200
    assert cl.get("/api/submissions/approved").json()["items"][0]["sample_id"] == "RD-101"
    m = cl.get("/api/map").json()["submissions"][0]
    assert (m["lat"], m["lon"]) == (5.8, 103.0)
    assert cl.post(f"/api/admin/submissions/{ref}/status", json=dict(status="rejected"), headers=cl.tok).status_code == 409
    assert cl.post("/api/submissions/track", json=dict(ref=ref, email="aina@umt.edu.my")).json()["status"] == "approved"


@pytest.mark.parametrize("patch,code", [
    (dict(sample_id="Dr Ahmad Ali"), 422), (dict(collected="May 2026"), 422), (dict(email="a@gmail.com"), 422),
    (dict(notes="patient owner phone number 0123"), 422), (dict(lat=51.5, lon=-0.1), 422), (dict(lon=None), 422),
    (dict(accession="x"), 422), (dict(data_type="Magic"), 422), (dict(sample_id="CH1_W"), 409),
])
def test_submission_validation(cl, patch, code):
    assert cl.post("/api/submissions", json={**SUB, **patch}).status_code == code


def test_duplicate_submission_blocked_until_rejected(cl):
    ref = cl.post("/api/submissions", json=SUB).json()["ref"]
    assert cl.post("/api/submissions", json=SUB).status_code == 409
    cl.post(f"/api/admin/submissions/{ref}/status", json=dict(status="rejected"), headers=cl.tok)
    assert cl.post("/api/submissions", json=SUB).status_code == 201


def test_submission_admin_needs_token(cl):
    ref = cl.post("/api/submissions", json=SUB).json()["ref"]
    assert cl.post(f"/api/admin/submissions/{ref}/status", json=dict(status="approved")).status_code == 401
    assert ref in [s["ref"] for s in cl.get("/api/admin/queue", headers=cl.tok).json()["submissions"]]


# ---------- map, grants, ongoing, config ----------
def test_map_sites_are_coarse_and_sourced(cl):
    m = cl.get("/api/map").json()
    assert len(m["sites"]) == 5 and all(s["source"] for s in m["sites"])
    assert all(round(s["lat"], 1) == s["lat"] and round(s["lon"], 1) == s["lon"] for s in m["sites"])
    by = {s["name"]: s for s in m["sites"]}
    assert by["Chagar Hutang, Pulau Redang"]["samples"] == 2 and by["TCIC, Rantau Abang"]["samples"] == 4


def test_grants_verified_and_https(cl):
    g = cl.get("/api/grants").json()["items"]
    assert len(g) >= 5 and all(x["url"].startswith("https://") and x["verified_on"] for x in g)
    assert {x["scope"] for x in cl.get("/api/grants?scope=malaysia").json()["items"]} == {"malaysia"}
    assert "confirm on the funder page" in cl.get("/api/grants").json()["note"]


def test_no_deadlines_or_amounts_invented(cl):
    blob = json.dumps(cl.get("/api/grants").json()["items"])
    import re
    assert not re.search(r"(RM|USD|\$|£)\s?\d", blob) and not re.search(r"\b(deadline|closes)\b.*\d{4}", blob, re.I)


def test_ongoing(cl):
    REQ = dict(name="Aina", email="aina@umt.edu.my", data_type="WGS", analysis="roh", summary="inbreeding in 5 captive turtles, data on server, permit approved")
    ref = cl.post("/api/requests", json=REQ).json()["ref"]
    assert cl.get("/api/ongoing").json()["requests"] == []
    for st in ("under_review", "approved"):
        cl.post(f"/api/admin/requests/{ref}/status", json=dict(status=st), headers=cl.tok)
    o = cl.get("/api/ongoing").json()
    assert o["requests"] == [dict(analysis="Runs of homozygosity (inbreeding)", status="approved", n=1)]
    assert any(p["state"] == "running" for p in o["pipeline"])


def test_whatsapp_config(tmp_path, monkeypatch):
    monkeypatch.setenv("UMT_WHATSAPP", "+60 12-345")  # invalid
    assert TestClient(create_app(tmp_path, llm=None)).get("/api/config").json()["whatsapp"] == ""
    monkeypatch.setenv("UMT_WHATSAPP", "+60123456789")
    assert TestClient(create_app(tmp_path, llm=None)).get("/api/config").json()["whatsapp"] == "60123456789"


# ---------- AI knows the new areas ----------
def test_ai_answers_grants_and_sites(cl):
    a = cl.post("/api/ask", json=dict(q="Which grants can fund sea turtle conservation?")).json()
    assert a["citations"] and any(c["kind"] == "grant" for c in a["citations"])
    b = cl.post("/api/ask", json=dict(q="Where is the Redang sampling site on the map?")).json()
    assert any(c["kind"] == "site" for c in b["citations"])


def test_ai_does_not_invent_grant_deadlines(cl):
    a = cl.post("/api/ask", json=dict(q="What is the deadline and how much is the Rufford grant?")).json()
    assert a["mode"] == "none"


def test_proposal_check_suggests_grants(cl):
    r = cl.post("/api/proposals/check", json=dict(title="Conservation genomics of green turtles", aims="Species conservation through genome data", methods="", data_needed="", timeline="")).json()
    assert r["grants"] and all(g["url"].startswith("https://") for g in r["grants"])
