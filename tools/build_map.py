"""Build app/static/my_map.json: Malaysia + neighbouring outlines as SVG paths (equirectangular, 1 unit = 0.01 degree).

Source: datasets/geo-countries (Natural Earth based, public domain). Usage: python3 tools/build_map.py countries.geojson
"""
import json
import sys
from pathlib import Path

BBOX = (96.0, -1.5, 121.0, 9.5)  # lon0, lat0, lon1, lat1 (covers Peninsular Malaysia and Borneo)
NEIGH = {"MYS": 0.012, "THA": 0.04, "IDN": 0.04, "BRN": 0.01, "SGP": 0.005, "PHL": 0.05, "VNM": 0.06, "KHM": 0.06, "MMR": 0.06}


def rdp(pts, eps):
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    den = (dx * dx + dy * dy) ** 0.5 or 1e-12
    dmax, idx = 0, 0
    for i in range(1, len(pts) - 1):
        d = abs(dy * pts[i][0] - dx * pts[i][1] + x2 * y1 - y2 * x1) / den
        if d > dmax:
            dmax, idx = d, i
    if dmax > eps:
        return rdp(pts[: idx + 1], eps)[:-1] + rdp(pts[idx:], eps)
    return [pts[0], pts[-1]]


def ring_path(ring, eps):
    pts = [(x, y) for x, y in ring]
    if not any(BBOX[0] <= x <= BBOX[2] and BBOX[1] <= y <= BBOX[3] for x, y in pts):
        return ""
    far = max(range(len(pts)), key=lambda i: (pts[i][0] - pts[0][0]) ** 2 + (pts[i][1] - pts[0][1]) ** 2)  # split closed ring
    s = rdp(pts[: far + 1], eps)[:-1] + rdp(pts[far:], eps)
    if len(s) < 4:
        return ""
    return "M" + "L".join(f"{round((x - BBOX[0]) * 100)},{round((BBOX[3] - y) * 100)}" for x, y in s) + "Z"


def main(src):
    d = json.loads(Path(src).read_text())
    out = []
    for f in d["features"]:
        iso = f["properties"].get("ISO3166-1-Alpha-3") or f["properties"].get("ISO_A3")
        if iso not in NEIGH:
            continue
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        paths = [p for poly in polys for ring in poly[:1] for p in [ring_path(ring, NEIGH[iso])] if p]
        out.append(dict(iso=iso, name=f["properties"].get("name") or f["properties"].get("ADMIN"), path="".join(paths)))
    res = dict(bbox=BBOX, w=round((BBOX[2] - BBOX[0]) * 100), h=round((BBOX[3] - BBOX[1]) * 100), countries=out,
               source="datasets/geo-countries (Natural Earth, public domain), simplified")
    Path(__file__).resolve().parents[1].joinpath("app/static/my_map.json").write_text(json.dumps(res, separators=(",", ":")))
    print({c["iso"]: len(c["path"]) for c in out}, "total bytes", sum(len(c["path"]) for c in out))


if __name__ == "__main__":
    main(sys.argv[1])
