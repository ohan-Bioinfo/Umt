"""Live check of the deployed home figure. Reads nothing secret."""
from playwright.sync_api import sync_playwright

U = "https://umt-hub-production.up.railway.app"
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1360, "height": 860})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("response", lambda r: errs.append((r.status, r.url)) if r.status >= 400 else None)
    pg.goto(U); pg.wait_for_selector("#stage canvas.fx"); pg.wait_for_timeout(1800)
    print("stage running:", pg.evaluate("SeqStage.state().running"), "| theme:", pg.evaluate("document.documentElement.dataset.theme"))
    box = pg.locator("#stage").bounding_box(); pg.mouse.move(box["x"] + box["width"] * 0.4, box["y"] + box["height"] * 0.3, steps=6); pg.wait_for_timeout(400)
    print("hover card:", pg.inner_text(".stage-card").replace("\n", " | ")[:110])
    for r in ("analysis", "data", "news", "map", "grants", "ongoing", "submit"):
        pg.goto(f"{U}/#/{r}"); pg.wait_for_timeout(500)
    print("stopped off home:", pg.evaluate("SeqStage.state()") is None)
    b.close()
print("errors:", errs)
