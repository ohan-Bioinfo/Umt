from playwright.sync_api import sync_playwright
import os
out = os.environ["TMPDIR"] + "/umt-now/"
os.makedirs(out, exist_ok=True)
U = "https://umt-hub-production.up.railway.app"
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1360, "height": 900})
    for n, path in (("home", "/"), ("data", "/#/data"), ("analysis", "/#/analysis")):
        pg.goto(U + path); pg.wait_for_selector("main *"); pg.wait_for_timeout(700); pg.screenshot(path=out + n + ".png")
    b.close()
