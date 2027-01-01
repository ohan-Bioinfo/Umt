from playwright.sync_api import sync_playwright

U = "https://umt-hub-production.up.railway.app"
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_context(viewport={"width": 1360, "height": 900}, color_scheme="dark").new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("response", lambda r: errs.append((r.status, r.url)) if r.status >= 400 else None)
    pg.goto(U); pg.wait_for_selector(".hero")
    print("theme:", pg.evaluate("document.documentElement.dataset.theme"), "| tiles:", pg.locator(".tile").count(), "| nav:", pg.locator("#nav a").count())
    for r in ("news", "map", "grants", "ongoing", "submit"):
        pg.goto(f"{U}/#/{r}"); pg.wait_for_timeout(600)
        if r == "news": pg.wait_for_selector("#nbody .news li", timeout=40000); print("news items:", pg.locator("#nbody .news li").count())
        if r == "map": pg.wait_for_selector("#msvg .mk"); print("map markers:", pg.locator("#msvg .mk").count())
        if r == "grants": pg.wait_for_selector("#gc .card"); print("grants:", pg.locator("#gc .card").count())
        if r == "ongoing": pg.wait_for_selector(".steps li"); print("steps:", pg.locator(".steps li").count())
        if r == "submit": pg.wait_for_selector("#sf"); print("submit form ok")
    b.close()
print("errors:", errs)
