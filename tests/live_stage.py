"""Live check of the deployed turtle-shaped home figure."""
import math
from playwright.sync_api import sync_playwright

U = "https://umt-hub-production.up.railway.app"
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1360, "height": 860})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("response", lambda r: errs.append((r.status, r.url)) if r.status >= 400 else None)
    pg.goto(U); pg.wait_for_selector("#stage canvas.fx"); pg.wait_for_timeout(1800)
    st = pg.evaluate("SeqStage.state()"); print("running:", st["running"], "| particles:", st["particles"], "| theme:", pg.evaluate("document.documentElement.dataset.theme"))
    box = pg.locator("#stage").bounding_box(); g = st["geom"]; seen = []
    for u in (0.72, 0.25, -0.15, -0.62):
        c, s = math.cos(g["th"]), math.sin(g["th"]); x, y = g["cx"] + g["S"] * u * c, g["cy"] + g["S"] * u * s
        pg.mouse.move(box["x"] + x, box["y"] + y, steps=6); pg.wait_for_timeout(300); seen.append(pg.evaluate("SeqStage.state().stage"))
    print("stage head->tail:", seen)
    print("shape inside head / outside gap:", pg.evaluate("SeqStage.inside(0.86,0)"), not pg.evaluate("SeqStage.inside(0.2,0.85)"))
    for r in ("analysis", "data", "news", "map", "grants", "ongoing", "submit"):
        pg.goto(f"{U}/#/{r}"); pg.wait_for_timeout(500)
    print("stopped off home:", pg.evaluate("SeqStage.state()") is None)
    b.close()
print("errors:", errs)
