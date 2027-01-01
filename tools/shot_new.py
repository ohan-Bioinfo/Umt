import os
from playwright.sync_api import sync_playwright

out = os.environ["TMPDIR"] + "/umt-new/"
os.makedirs(out, exist_ok=True)
U = "http://127.0.0.1:8796"
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("response", lambda r: errs.append((r.status, r.url)) if r.status >= 400 else None)
    for n, path, sel in (("home", "/", ".hero2"), ("analysis", "/#/analysis", "#rf"), ("data", "/#/data", "#pane table"), ("map", "/#/map", "#msvg .mk"), ("grants", "/#/grants", "#gc .card"), ("ongoing", "/#/ongoing", ".stepper")):
        pg.goto(U + path); pg.wait_for_selector(sel); pg.wait_for_timeout(500)
        pg.screenshot(path=out + n + ".png", full_page=(n == "home"))
    pg.goto(U + "/"); pg.wait_for_selector(".hero2"); pg.click(".links summary"); pg.wait_for_timeout(200); pg.screenshot(path=out + "menu.png", clip=dict(x=0, y=0, width=1440, height=420))
    pg.set_viewport_size({"width": 390, "height": 844}); pg.goto(U + "/"); pg.wait_for_selector(".hero2"); pg.wait_for_timeout(400)
    pg.screenshot(path=out + "mobile.png", full_page=True)
    print("overflow x:", pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"))
    b.close()
print("errors:", errs)
