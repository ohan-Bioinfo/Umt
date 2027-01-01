import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from conftest import ROOT

GOOD_REQ = dict(name="Aina", email="aina@umt.edu.my", supervisor="Dr X", data_type="WGS", analysis="roh",
                summary="Compare inbreeding in 12 captive turtles; reads on the lab server; permit JPSM 2024 approved.")


@pytest.fixture()
def cl(tmp_path):
    app = create_app(tmp_path, llm=None, rate=1000)
    c = TestClient(app)
    c.tok = {"X-Admin-Token": app.state.token}
    return c


def test_overview_and_samples(cl):
    assert cl.get("/api/overview").json()["headline"]["genomes"] == 6
    assert len(cl.get("/api/samples").json()["items"]) == 6
    assert {s["grp"] for s in cl.get("/api/samples?group=wild").json()["items"]} == {"wild"}


def test_csv_export_has_sources(cl):
    r = cl.get("/api/export/facts.csv")
    assert r.status_code == 200 and "source" in r.text.splitlines()[0]
    assert cl.get("/api/export/nope.csv").status_code == 404


def test_security_headers(cl):
    assert "default-src 'self'" in cl.get("/healthz").headers["content-security-policy"]


def test_ask_unknown_and_known(cl):
    assert cl.post("/api/ask", json=dict(q="capital of France")).json()["mode"] == "none"
    assert cl.post("/api/ask", json=dict(q="what is heterozygosity")).json()["citations"]
    assert cl.post("/api/ask", json=dict(q="x" * 301)).status_code == 422


def test_request_validation(cl):
    assert cl.post("/api/requests", json=dict(GOOD_REQ, email="a@gmail.com")).status_code == 422
    assert cl.post("/api/requests", json=dict(GOOD_REQ, summary="x" * 2001)).status_code == 422
    assert cl.post("/api/requests", json=dict(GOOD_REQ, data_type="Magic")).status_code == 422


def test_request_flow_and_tracking(cl):
    r = cl.post("/api/requests", json=GOOD_REQ)
    assert r.status_code == 201
    ref = r.json()["ref"]
    assert cl.post("/api/requests/track", json=dict(ref=ref, email="aina@umt.edu.my")).json()["status"] == "submitted"
    assert cl.post("/api/requests/track", json=dict(ref=ref, email="other@umt.edu.my")).status_code == 404
    for st in ("under_review", "approved", "running", "done"):
        assert cl.post(f"/api/admin/requests/{ref}/status", json=dict(status=st, note="ok"), headers=cl.tok).status_code == 200
    assert cl.post(f"/api/admin/requests/{ref}/status", json=dict(status="submitted"), headers=cl.tok).status_code == 409
    assert cl.post(f"/api/admin/requests/{ref}/status", json=dict(status="bogus"), headers=cl.tok).status_code == 422


def test_cannot_skip_approval(cl):
    ref = cl.post("/api/requests", json=GOOD_REQ).json()["ref"]
    assert cl.post(f"/api/admin/requests/{ref}/status", json=dict(status="running"), headers=cl.tok).status_code == 409


def test_admin_routes_need_token(cl):
    ref = cl.post("/api/requests", json=GOOD_REQ).json()["ref"]
    for hdr in ({}, {"X-Admin-Token": "wrong"}):
        assert cl.get("/api/admin/queue", headers=hdr).status_code == 401
        assert cl.post(f"/api/admin/requests/{ref}/status", json=dict(status="under_review"), headers=hdr).status_code == 401
        assert cl.post(f"/api/admin/proposals/{ref}/status", json=dict(status="under_review"), headers=hdr).status_code == 401
    assert cl.get("/api/admin/queue", headers=cl.tok).status_code == 200


def test_proposal_draft_submit_review(cl):
    p = dict(name="Aina", email="aina@umt.edu.my", title="Inbreeding in captive turtles", aims="short")
    r = cl.post("/api/proposals", json=p)
    assert r.status_code == 201 and r.json()["status"] == "draft" and r.json()["check"]["score"] < 60
    ref = r.json()["ref"]
    assert "draft" not in [x["status"] for x in cl.get("/api/admin/queue", headers=cl.tok).json()["proposals"]]
    assert cl.post("/api/proposals/submit", json=dict(ref=ref, email="aina@umt.edu.my")).json()["status"] == "submitted"
    assert cl.post("/api/proposals/submit", json=dict(ref=ref, email="aina@umt.edu.my")).status_code == 409
    for st in ("under_review", "accepted"):
        assert cl.post(f"/api/admin/proposals/{ref}/status", json=dict(status=st), headers=cl.tok).status_code == 200
    assert cl.post("/api/proposals/track", json=dict(ref=ref, email="aina@umt.edu.my")).json()["status"] == "accepted"


def test_rate_limit(tmp_path):
    c = TestClient(create_app(tmp_path, llm=None, rate=3))
    codes = [c.post("/api/ask", json=dict(q="sequencer")).status_code for _ in range(5)]
    assert codes[:3] == [200] * 3 and codes[3] == 429


def test_llm_timeout_still_200(tmp_path):
    def slow(ctx, q):
        raise TimeoutError()
    c = TestClient(create_app(tmp_path, llm=slow))
    r = c.post("/api/ask", json=dict(q="which sequencer"))
    assert r.status_code == 200 and r.json()["mode"] == "extract"


def test_token_file_private(tmp_path):
    create_app(tmp_path, llm=None)
    assert oct((tmp_path / ".admin_token").stat().st_mode)[-3:] == "600"


def test_env_token_and_short_token_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("UMT_ADMIN_TOKEN", "a-long-enough-secret-123")
    a = create_app(tmp_path, llm=None)
    assert a.state.token == "a-long-enough-secret-123" and not (tmp_path / ".admin_token").exists()
    monkeypatch.setenv("UMT_ADMIN_TOKEN", "short")
    with pytest.raises(RuntimeError):
        create_app(tmp_path, llm=None)


def test_rate_limit_uses_forwarded_ip_when_trusted(tmp_path, monkeypatch):
    monkeypatch.setenv("UMT_TRUST_PROXY", "1")
    c = TestClient(create_app(tmp_path, llm=None, rate=2))
    h = lambda ip: {"X-Forwarded-For": f"9.9.9.9, {ip}"}
    assert [c.post("/api/ask", json=dict(q="sequencer"), headers=h("1.1.1.1")).status_code for _ in range(3)] == [200, 200, 429]
    assert c.post("/api/ask", json=dict(q="sequencer"), headers=h("2.2.2.2")).status_code == 200
