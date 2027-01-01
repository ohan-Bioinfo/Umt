"""UMT Sea Turtle Genomics Hub: FastAPI app. Binds 127.0.0.1 only (see run.sh)."""
import csv
import io
import json
import os
import re
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from . import ai, db
from . import news as newsmod

ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).parent / "static"
EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+\.)*umt\.edu\.my$", re.I)

REQ_FLOW = {"submitted": {"under_review", "rejected"}, "under_review": {"approved", "rejected"}, "approved": {"running"}, "running": {"done"}, "rejected": set(), "done": set()}
PRO_FLOW = {"draft": {"submitted"}, "submitted": {"under_review"}, "under_review": {"accepted", "changes_requested"}, "changes_requested": {"submitted"}, "accepted": set()}

TEAM = [  # roles from https://seatru.umt.edu.my/our-team/ (roles only, no personal details)
    ("Team Leader", 1, "Marine wildlife conservation"), ("Assistant Team Leader", 1, "Bioinformatics and computer science"),
    ("Senior Science Officer", 1, "Satellite oceanography and marine informatics"), ("Conservation Manager", 1, "Animal physiology, machine learning, media"),
    ("Operation Manager", 1, "Conservation biology, business, public relations"), ("Outreach Coordinator", 1, "Outreach and community engagement"),
    ("Scientific Coordinator", 1, "Animal behaviour"), ("Project Manager", 1, "Outreach, wildlife and marine conservation, consultancy"),
    ("Junior Marine Biologist", 2, "Marine biology, recreational fisheries, Chelonia behaviour"), ("Operation Assistant", 3, "Partnerships, outreach, maritime and wildlife"),
    ("Software Engineer", 3, "Computer science"), ("Turtle Ranger Leader", 1, "Sea turtle conservation"), ("Turtle Ranger", 1, "Sea turtle conservation"),
]
ROUTING = [  # suggestion only; SEATRU confirms
    ("Analysis requests", "Assistant Team Leader (bioinformatics) reviews; the Embryo team supplies the pipelines, and any run needs a separate approval."),
    ("Data retrieval", "Open to all; no review needed. Only open, sample-ID-level results are shown."),
    ("Proposals", "Scientific Coordinator and Team Leader review."),
]


class Limiter:
    def __init__(self, n=20, per=60):
        self.n, self.per, self.hits = n, per, defaultdict(deque)

    def check(self, key):
        now, q = time.time(), self.hits[key]
        while q and now - q[0] > self.per:
            q.popleft()
        if len(q) >= self.n:
            raise HTTPException(429, "Too many requests, please wait a minute.")
        q.append(now)


def _email(v):
    if not EMAIL.match(v or ""):
        raise ValueError("Use your UMT email (ending umt.edu.my).")
    return v.lower()


class AskIn(BaseModel):
    q: str = Field(min_length=2, max_length=300)


class RequestIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(max_length=120)
    supervisor: str = Field(default="", max_length=80)
    species: str = Field(default="Green turtle (Chelonia mydas)", max_length=80)
    data_type: str = Field(max_length=40)
    analysis: str = Field(default="advise", max_length=40)
    summary: str = Field(min_length=10, max_length=2000)
    _e = field_validator("email")(lambda cls, v: _email(v))

    @field_validator("data_type")
    @classmethod
    def _dt(cls, v):
        if v not in ai.DATA_TYPES:
            raise ValueError("Unknown data type")
        return v


class TriageIn(BaseModel):
    data_type: str = Field(default="", max_length=40)
    analysis: str = Field(default="advise", max_length=40)
    summary: str = Field(default="", max_length=2000)
    supervisor: str = Field(default="", max_length=80)


class ProposalIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(max_length=120)
    title: str = Field(min_length=4, max_length=160)
    species: str = Field(default="Green turtle (Chelonia mydas)", max_length=80)
    aims: str = Field(default="", max_length=4000)
    methods: str = Field(default="", max_length=4000)
    data_needed: str = Field(default="", max_length=2000)
    timeline: str = Field(default="", max_length=1000)
    submit: bool = False
    _e = field_validator("email")(lambda cls, v: _email(v))


class ProposalCheckIn(BaseModel):
    title: str = Field(default="", max_length=160)
    aims: str = Field(default="", max_length=4000)
    methods: str = Field(default="", max_length=4000)
    data_needed: str = Field(default="", max_length=2000)
    timeline: str = Field(default="", max_length=1000)


class SubmissionIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(max_length=120)
    sample_id: str = Field(min_length=2, max_length=40)
    species: str = Field(default="Chelonia mydas", max_length=80)
    site: str = Field(min_length=2, max_length=120)
    collected: str = Field(max_length=10)
    data_type: str = Field(max_length=40)
    accession: str = Field(default="", max_length=30)
    storage: str = Field(default="", max_length=200)
    lat: Optional[float] = None
    lon: Optional[float] = None
    notes: str = Field(default="", max_length=500)
    _e = field_validator("email")(lambda cls, v: _email(v))

    @field_validator("sample_id")
    @classmethod
    def _sid(cls, v):
        if not re.match(r"^[A-Za-z0-9_.-]{2,40}$", v):
            raise ValueError("Sample ID: letters, digits, _ . - only. Use a code, never a personal name.")
        return v

    @field_validator("collected")
    @classmethod
    def _col(cls, v):
        if not re.match(r"^\d{4}-\d{2}(-\d{2})?$", v):
            raise ValueError("Collection date as YYYY-MM or YYYY-MM-DD")
        return v

    @field_validator("data_type")
    @classmethod
    def _dt(cls, v):
        if v not in ai.DATA_TYPES:
            raise ValueError("Unknown data type")
        return v

    @field_validator("accession")
    @classmethod
    def _acc(cls, v):
        if v and not re.match(r"^[A-Za-z0-9_.-]{4,30}$", v):
            raise ValueError("Accession looks wrong (for example ERR1234567 or PRJEB12345)")
        return v

    @field_validator("notes", "storage")
    @classmethod
    def _nopii(cls, v):
        if ai.PERSONAL.search(v):
            raise ValueError("Remove personal or human-subject details")
        return v


class TrackIn(BaseModel):
    ref: str = Field(min_length=4, max_length=20)
    email: str = Field(max_length=120)


class StatusIn(BaseModel):
    status: str = Field(max_length=30)
    note: str = Field(default="", max_length=1000)


def _now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _csv(rows, cols):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(cols)
    for r in rows:
        w.writerow([("'" + str(v)) if isinstance(v, str) and v[:1] in "=+-@" else v for v in (r[c] for c in cols)])
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=export.csv"})


SUB_FLOW = {"submitted": {"approved", "rejected"}, "approved": set(), "rejected": set()}
MY_BOX = (0.8, 7.6, 99.0, 119.6)  # lat0, lat1, lon0, lon1: Malaysia and margin


def create_app(data_dir: Optional[Path] = None, llm="auto", rate=20, news_fetch=None):
    data_dir = Path(data_dir or os.environ.get("UMT_DATA", ROOT / "data"))
    data_dir.mkdir(parents=True, exist_ok=True)
    conn = db.connect(data_dir / "umt.db")
    db.init(conn)
    snap = data_dir / "turtle_snapshot.json"
    db.seed(conn, snap if snap.exists() else ROOT / "data" / "turtle_snapshot.json")
    pub = data_dir / "public_data.json"
    db.seed_public(conn, pub if pub.exists() else ROOT / "data" / "public_data.json")
    tok_file = data_dir / ".admin_token"
    token = os.environ.get("UMT_ADMIN_TOKEN", "").strip()  # hosted: set as a secret variable
    if token and len(token) < 16:
        raise RuntimeError("UMT_ADMIN_TOKEN must be at least 16 characters")
    if not token:
        if not tok_file.exists():
            tok_file.write_text(secrets.token_urlsafe(24))
            tok_file.chmod(0o600)
        token = tok_file.read_text().strip()
    if llm == "auto":
        m = os.environ.get("UMT_LLM_MODEL")
        llm = ai.ollama_llm(m, timeout=int(os.environ.get("UMT_LLM_TIMEOUT", "25"))) if m else None
    lim = Limiter(rate)

    app = FastAPI(title="UMT Sea Turtle Genomics Hub", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.conn, app.state.token = conn, token

    @app.middleware("http")
    async def headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    trust_proxy = os.environ.get("UMT_TRUST_PROXY") == "1"

    def limited(request: Request):
        ip = request.client.host if request.client else "?"
        if trust_proxy and request.headers.get("x-forwarded-for"):
            ip = request.headers["x-forwarded-for"].split(",")[-1].strip()  # last hop is added by the platform proxy
        lim.check(ip)

    def admin(x_admin_token: str = Header(default="")):
        if not secrets.compare_digest(x_admin_token.encode(), token.encode()):
            raise HTTPException(401, "Reviewer token required")

    def log(kind, ref, actor, detail=""):
        conn.execute("INSERT INTO events(ts,kind,ref,actor,detail) VALUES(?,?,?,?,?)", (_now(), kind, ref, actor, detail[:300]))

    def rows(sql, *a):
        return [dict(r) for r in conn.execute(sql, a)]

    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    @app.get("/api/overview")
    def overview():
        d = json.loads((data_dir / "turtle_snapshot.json").read_text()) if snap.exists() else json.loads((ROOT / "data/turtle_snapshot.json").read_text())
        return dict(headline=d["headline"], species=rows("SELECT * FROM species"), pipeline=rows("SELECT step,state FROM pipeline ORDER BY id"),
                    generated=d["generated"], source="rack snapshot", ai=dict(llm=bool(llm)),
                    counts=dict(samples=conn.execute("SELECT COUNT(*) FROM samples").fetchone()[0], analyses=conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]))

    @app.get("/api/analyses")
    def analyses():
        out = rows("SELECT * FROM analyses ORDER BY name")
        for a in out:
            a["data_types"] = a["data_types"].split(",")
        return dict(items=out, data_types=ai.DATA_TYPES)

    @app.get("/api/samples")
    def samples(group: str = "", q: str = ""):
        out = rows("SELECT * FROM samples ORDER BY sample")
        if group:
            out = [s for s in out if s["grp"] == group]
        if q:
            ql = q.lower()[:60]
            out = [s for s in out if ql in json.dumps(s).lower()]
        return dict(items=out, groups=sorted({r["grp"] for r in rows("SELECT grp FROM samples")}))

    @app.get("/api/datasets")
    def datasets():
        return dict(items=rows("SELECT * FROM datasets ORDER BY id"))

    @app.get("/api/facts")
    def facts():
        return dict(items=rows("SELECT key,value,source,derivation FROM facts ORDER BY key"))

    @app.get("/api/literature")
    def literature():
        return dict(items=rows("SELECT * FROM literature ORDER BY year DESC, id"))

    @app.get("/api/export/{name}.csv")
    def export(name: str):
        if name == "samples":
            return _csv(rows("SELECT * FROM samples ORDER BY sample"), ["sample", "grp", "group_label", "ena_run", "weight_kg", "ccl_cm", "depth_x", "map_verdict", "het_pct", "froh_pct", "cr_haplotype"])
        if name == "facts":
            return _csv(rows("SELECT * FROM facts ORDER BY key"), ["key", "value", "source", "derivation"])
        if name == "public":
            return _csv(rows("SELECT * FROM public_studies ORDER BY malaysia DESC, own DESC, gb DESC"), ["accession", "own", "strategy", "runs", "samples", "gb", "countries", "title", "url"])
        if name == "datasets":
            return _csv(rows("SELECT * FROM datasets ORDER BY id"), ["kind", "accession", "title", "url", "note"])
        raise HTTPException(404, "Unknown export")

    @app.get("/api/team")
    def team():
        return dict(roles=[dict(role=r, count=n, focus=f) for r, n, f in TEAM], routing=[dict(area=a, who=w) for a, w in ROUTING],
                    note="Roles from the public SEATRU team page. Routing is a suggestion for SEATRU to confirm.")

    @app.post("/api/ask")
    def ask(body: AskIn, _=Depends(limited)):
        return ai.answer(conn, body.q, llm=llm)

    @app.post("/api/requests/triage")
    def req_triage(body: TriageIn, _=Depends(limited)):
        return ai.triage(conn, body.model_dump())

    @app.post("/api/requests", status_code=201)
    def req_create(body: RequestIn, _=Depends(limited)):
        ref = "REQ-" + secrets.token_hex(3).upper()
        t = ai.triage(conn, body.model_dump())
        conn.execute("INSERT INTO requests VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (ref, _now(), body.name, body.email, body.supervisor, body.species, body.data_type,
                                                                           body.analysis, body.summary, "submitted", json.dumps(t), ""))
        log("request_submitted", ref, "student")
        conn.commit()
        return dict(ref=ref, status="submitted", triage=t, message="Received. Nothing runs until a reviewer approves it and the Embryo team confirms the run.")

    @app.post("/api/requests/track")
    def req_track(body: TrackIn, _=Depends(limited)):
        r = conn.execute("SELECT * FROM requests WHERE ref=? AND email=?", (body.ref.upper(), body.email.lower())).fetchone()
        if not r:
            raise HTTPException(404, "No request with that reference and email")
        return dict(ref=r["ref"], created=r["created"], status=r["status"], analysis=r["analysis"], summary=r["summary"], note=r["reviewer_note"], triage=json.loads(r["ai_json"] or "{}"))

    @app.post("/api/proposals/check")
    def pro_check(body: ProposalCheckIn, _=Depends(limited)):
        return ai.check_proposal(conn, body.model_dump())

    @app.post("/api/proposals", status_code=201)
    def pro_create(body: ProposalIn, _=Depends(limited)):
        ref = "PRP-" + secrets.token_hex(3).upper()
        chk = ai.check_proposal(conn, body.model_dump())
        status = "submitted" if body.submit else "draft"
        conn.execute("INSERT INTO proposals VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (ref, _now(), body.name, body.email, body.title, body.species, body.aims, body.methods,
                                                                            body.data_needed, body.timeline, status, json.dumps(chk), ""))
        log("proposal_" + status, ref, "student")
        conn.commit()
        return dict(ref=ref, status=status, check=chk)

    @app.post("/api/proposals/submit")
    def pro_submit(body: TrackIn, _=Depends(limited)):
        r = conn.execute("SELECT * FROM proposals WHERE ref=? AND email=?", (body.ref.upper(), body.email.lower())).fetchone()
        if not r:
            raise HTTPException(404, "No proposal with that reference and email")
        if "submitted" not in PRO_FLOW.get(r["status"], set()):
            raise HTTPException(409, f"A proposal that is {r['status']} cannot be submitted")
        conn.execute("UPDATE proposals SET status='submitted' WHERE ref=?", (r["ref"],))
        log("proposal_submitted", r["ref"], "student")
        conn.commit()
        return dict(ref=r["ref"], status="submitted")

    @app.post("/api/proposals/track")
    def pro_track(body: TrackIn, _=Depends(limited)):
        r = conn.execute("SELECT * FROM proposals WHERE ref=? AND email=?", (body.ref.upper(), body.email.lower())).fetchone()
        if not r:
            raise HTTPException(404, "No proposal with that reference and email")
        return dict(ref=r["ref"], created=r["created"], status=r["status"], title=r["title"], note=r["reviewer_note"], check=json.loads(r["ai_json"] or "{}"))

    # ---- reviewer ----
    @app.get("/api/admin/queue", dependencies=[Depends(admin)])
    def queue():
        return dict(requests=rows("SELECT * FROM requests ORDER BY created DESC"), proposals=rows("SELECT * FROM proposals WHERE status!='draft' ORDER BY created DESC"),
                    submissions=rows("SELECT * FROM submissions ORDER BY created DESC"),
                    events=rows("SELECT ts,kind,ref,actor FROM events ORDER BY id DESC LIMIT 30"))

    def _move(table, flow, ref, body):
        r = conn.execute(f"SELECT status FROM {table} WHERE ref=?", (ref,)).fetchone()
        if not r:
            raise HTTPException(404, "Not found")
        if body.status not in flow:
            raise HTTPException(422, "Unknown status")
        if body.status not in flow[r["status"]]:
            raise HTTPException(409, f"Cannot move from {r['status']} to {body.status}")
        conn.execute(f"UPDATE {table} SET status=?, reviewer_note=? WHERE ref=?", (body.status, body.note, ref))
        log(f"{table}_{body.status}", ref, "reviewer", body.note)
        conn.commit()
        return dict(ref=ref, status=body.status)

    @app.post("/api/admin/requests/{ref}/status", dependencies=[Depends(admin)])
    def req_status(ref: str, body: StatusIn):
        return _move("requests", REQ_FLOW, ref, body)

    @app.post("/api/admin/proposals/{ref}/status", dependencies=[Depends(admin)])
    def pro_status(ref: str, body: StatusIn):
        return _move("proposals", PRO_FLOW, ref, body)

    # ---- v2: news, map, grants, ongoing, submissions, config ----
    wa = os.environ.get("UMT_WHATSAPP", "").strip().lstrip("+")
    wa = wa if re.match(r"^\d{8,15}$", wa) else ""

    @app.get("/api/config")
    def config():
        return dict(whatsapp=wa, llm=bool(llm))

    @app.get("/api/news")
    def news(scope: str = "global", _=Depends(limited)):
        if scope not in ("global", "malaysia"):
            raise HTTPException(422, "scope must be global or malaysia")
        return dict(scope=scope, **newsmod.build(conn, scope, news_fetch))

    @app.get("/api/map")
    def sitemap():
        sites = rows("SELECT * FROM sites ORDER BY id")
        for st in sites:
            umt = st["kind"] == "umt"
            grp = "wild" if "Chagar" in st["name"] else "captive%"
            st["samples"] = conn.execute("SELECT COUNT(*) FROM samples WHERE grp LIKE ?", (grp,)).fetchone()[0] if umt else None
            recs = rows("SELECT accession,kind,title,detail,url,verified FROM public_records WHERE place=? ORDER BY kind, accession", st["name"])
            if umt:  # this project's own deposit, by group
                own = rows("SELECT sample, ena_run FROM samples WHERE grp LIKE ? ORDER BY sample", grp)
                recs = [dict(accession="PRJEB123522", kind="BioProject", title="This project: whole-genome sequencing of six green turtles", detail=f"{len(own)} runs at this place: " + ", ".join(f"{o['sample']} ({o['ena_run']})" for o in own),
                             url="https://www.ebi.ac.uk/ena/browser/view/PRJEB123522", verified="2027-01-01")] + recs
            st["records"] = recs
        subs = rows("SELECT sample_id,species,site,collected,data_type,accession,lat,lon FROM submissions WHERE status='approved' AND lat IS NOT NULL")
        unplaced = rows("SELECT accession,kind,title,detail,url,verified FROM public_records WHERE place='Malaysia (place not stated)' ORDER BY kind, accession")
        tot = conn.execute("SELECT COUNT(DISTINCT accession) n, SUM(runs) r FROM public_studies").fetchone()
        return dict(sites=sites, submissions=subs, unplaced=unplaced, public=dict(studies=tot["n"], runs=tot["r"], malaysia_linked=conn.execute("SELECT COUNT(DISTINCT accession) FROM public_studies WHERE malaysia=1").fetchone()[0], rows=conn.execute("SELECT COUNT(*) FROM public_studies").fetchone()[0]),
                    note="Positions are rounded to 0.1 degree (about 10 km) to protect nesting sites. Singapore is a country-level marker.")

    @app.get("/api/public")
    def public(scope: str = "all", q: str = ""):
        st = rows("SELECT * FROM public_studies ORDER BY malaysia DESC, singapore DESC, own DESC, gb DESC")
        if scope == "malaysia":
            st = [x for x in st if x["malaysia"] or x["singapore"] or x["own"]]
        if q:
            ql = q.lower()[:60]
            st = [x for x in st if ql in json.dumps(x).lower()]
        return dict(items=st, records=rows("SELECT * FROM public_records ORDER BY place, kind, accession"),
                    note="Metadata from the project's inventory of public Chelonia mydas data (ENA/SRA BioProjects, GenBank). Malaysia and Singapore records were re-checked against ENA and NCBI on 2027-01-01; the rest are from the 2026-12-30 inventory and are links to the source records, not copies.")

    @app.get("/api/grants")
    def grants(scope: str = ""):
        g = rows("SELECT name,funder,scope,focus,summary,url,verified_on FROM grants ORDER BY scope DESC, name")
        return dict(items=[x for x in g if not scope or x["scope"] == scope], note="Directory only. Deadlines, amounts and eligibility change: always confirm on the funder page.")

    @app.get("/api/ongoing")
    def ongoing():
        return dict(pipeline=rows("SELECT step,state FROM pipeline ORDER BY id"),
                    requests=rows("SELECT COALESCE(a.name,'Analysis to be decided') AS analysis, r.status, COUNT(*) AS n FROM requests r LEFT JOIN analyses a ON a.key=r.analysis WHERE r.status IN ('approved','running') GROUP BY r.analysis, r.status"),
                    proposals_accepted=conn.execute("SELECT COUNT(*) FROM proposals WHERE status='accepted'").fetchone()[0],
                    submissions_approved=conn.execute("SELECT COUNT(*) FROM submissions WHERE status='approved'").fetchone()[0])

    @app.get("/api/submissions/approved")
    def subs_approved():
        return dict(items=rows("SELECT sample_id,species,site,collected,data_type,accession,storage FROM submissions WHERE status='approved' ORDER BY created DESC"))

    @app.post("/api/submissions", status_code=201)
    def sub_create(body: SubmissionIn, _=Depends(limited)):
        if (body.lat is None) != (body.lon is None):
            raise HTTPException(422, "Give both latitude and longitude, or neither")
        lat = lon = None
        if body.lat is not None:
            if not (MY_BOX[0] <= body.lat <= MY_BOX[1] and MY_BOX[2] <= body.lon <= MY_BOX[3]):
                raise HTTPException(422, "Coordinates must be in Malaysian waters or land")
            lat, lon = round(body.lat, 1), round(body.lon, 1)  # coarse on purpose
        if conn.execute("SELECT 1 FROM submissions WHERE sample_id=? AND status!='rejected'", (body.sample_id,)).fetchone() or conn.execute("SELECT 1 FROM samples WHERE sample=?", (body.sample_id,)).fetchone():
            raise HTTPException(409, "That sample ID is already in the hub")
        ref = "SUB-" + secrets.token_hex(3).upper()
        conn.execute("INSERT INTO submissions VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (ref, _now(), body.name, body.email, body.sample_id, body.species, body.site, body.collected, body.data_type,
                                                                                   body.accession, body.storage, lat, lon, body.notes, "submitted", ""))
        log("submission_submitted", ref, "student")
        conn.commit()
        return dict(ref=ref, status="submitted", message="Metadata received. It appears in the hub only after a reviewer approves it.", lat=lat, lon=lon)

    @app.post("/api/submissions/track")
    def sub_track(body: TrackIn, _=Depends(limited)):
        r = conn.execute("SELECT * FROM submissions WHERE ref=? AND email=?", (body.ref.upper(), body.email.lower())).fetchone()
        if not r:
            raise HTTPException(404, "No submission with that reference and email")
        return dict(ref=r["ref"], created=r["created"], status=r["status"], title=f"Sample {r['sample_id']}", note=r["reviewer_note"])

    @app.post("/api/admin/submissions/{ref}/status", dependencies=[Depends(admin)])
    def sub_status(ref: str, body: StatusIn):
        return _move("submissions", SUB_FLOW, ref, body)

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
