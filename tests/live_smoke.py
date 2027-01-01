"""Live smoke test for the deployed hub. Reads the reviewer token from a local file; never prints it."""
import json
import urllib.request
from pathlib import Path

U = "https://umt-hub-production.up.railway.app"
T = (Path.home() / "mega_disk/embryo/apps/Umt/data/.railway_admin_token").read_text().strip()


def call(path, body=None, tok=None):
    h = {"Content-Type": "application/json"}
    if tok:
        h["X-Admin-Token"] = T
    req = urllib.request.Request(U + path, json.dumps(body).encode() if body is not None else None, h)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, {}


print("admin without token:", call("/api/admin/queue")[0])
s, q = call("/api/admin/queue", tok=True)
print("admin with token:", s, "| requests kept from v1 deploy:", [(r["ref"], r["status"]) for r in q["requests"]])
s, r = call("/api/submissions", dict(name="Deploy smoke", email="smoke@umt.edu.my", sample_id="SMOKE-01", site="Test site", collected="2026-05", data_type="WGS", notes="SMOKE TEST after v2 deploy, ignore"))
print("submission:", s, r.get("ref"))
print("reject it:", call(f"/api/admin/submissions/{r['ref']}/status", dict(status="rejected", note="Deployment smoke test"), tok=True))
print("bad email:", call("/api/submissions", dict(name="x y", email="a@gmail.com", sample_id="ZZ-1", site="s", collected="2026-05", data_type="WGS"))[0])
