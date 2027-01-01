import os
from playwright.sync_api import sync_playwright

out = os.environ["TMPDIR"] + "/umt-new/"
U = "http://127.0.0.1:8796"
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(U + "/#/news"); pg.wait_for_selector("#nbody .news li", timeout=40000); pg.screenshot(path=out + "news.png")
    pg.goto(U + "/#/proposals"); pg.wait_for_selector("#pf")
    pg.fill("#pf [name=title]", "Conservation genomics of green turtles"); pg.fill("#pf [name=aims]", "Species conservation using genome data to guide breeding of captive turtles.")
    pg.wait_for_selector("#pcheck .ring", timeout=8000); pg.screenshot(path=out + "proposals.png")
    pg.goto(U + "/#/"); pg.wait_for_selector(".hero2"); pg.click("#themeBtn"); pg.wait_for_timeout(300); pg.screenshot(path=out + "dark.png")
    b.close()
