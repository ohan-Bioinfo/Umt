import os
from playwright.sync_api import sync_playwright

U = "http://127.0.0.1:8796"
out = os.environ["TMPDIR"] + "/umt-pubmap/"
os.makedirs(out, exist_ok=True)
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1360, "height": 900})
    pg.on("pageerror", lambda e: errs.append(("pageerror", str(e))))
    pg.on("console", lambda m: errs.append(("console", m.text)) if m.type == "error" else None)
    pg.on("response", lambda r: errs.append((r.status, r.url)) if r.status >= 400 else None)
    # ---- home page map ----
    pg.goto(U + "/"); pg.wait_for_selector(".mapband #msvg .mk"); pg.wait_for_timeout(500)
    print("home map present:", pg.locator(".mapband").count() == 1, "| markers:", pg.locator(".mapband #msvg .mk").count(), "| default view:", pg.get_attribute("#msvg", "viewBox"))
    print("map labels on peninsular:", pg.locator("#msvg .mlab").evaluate_all("els => els.map(e => e.textContent)"))
    chips = pg.locator(".mapband .places .acc b").all_inner_texts(); print("accession chips in places:", chips)
    print("unplaced chips:", pg.locator(".unpl .acc b").all_inner_texts())
    hrefs = pg.locator(".mapband .acc").evaluate_all("els => els.map(e => e.href)")
    print("links are ENA/NCBI:", all(h.startswith(("https://www.ebi.ac.uk/ena/browser/view/", "https://www.ncbi.nlm.nih.gov/nuccore/")) for h in hrefs), len(hrefs))
    print("summary line:", pg.locator(".mapband p.note").nth(1).inner_text()[:150])
    pg.evaluate("document.querySelector('.mapband').scrollIntoView({block:'start'})"); pg.wait_for_timeout(900); pg.screenshot(path=out + "home-map.png")
    pg.click("#mv [data-v=bor]"); pg.wait_for_timeout(300); print("borneo labels:", pg.locator("#msvg .mlab").evaluate_all("els => els.map(e => e.textContent)"))
    pg.click("#mv [data-v=all]"); pg.wait_for_timeout(300); print("all-view labels (none expected):", pg.locator("#msvg .mlab").count())
    pg.click("#mv [data-v=pen]")
    pg.click("#places li[data-i='0']"); print("place select:", pg.locator("#places li.sel").count() == 1)
    # ---- Data tab via deep link ----
    pg.goto(U + "/#/data/public"); pg.wait_for_selector("#pane table"); pg.wait_for_timeout(300)
    print("data tab active:", pg.inner_text("#tabs .on"), "| BioProject rows:", pg.locator("#pane table").first.locator("tbody tr").count())
    print("no 'All species' button:", pg.locator("[data-p]").count() == 0, "| Singapore/Pacific text on page:", any(w in pg.inner_text("#pane") for w in ("Singapore", "Guam", "Samoa", "Pacific")))
    print("ours badge:", pg.locator("#pane .st.done").count(), "| records table rows:", pg.locator("#pane table").nth(1).locator("tbody tr").count())
    pg.screenshot(path=out + "data-public.png", full_page=False)
    # ---- full map page ----
    pg.goto(U + "/#/map"); pg.wait_for_selector("#msvg .mk"); pg.wait_for_timeout(300); print("map page default view:", pg.get_attribute("#msvg", "viewBox"), "| chips:", pg.locator(".places .acc").count())
    pg.screenshot(path=out + "map-page.png")
    # ---- AI ----
    pg.goto(U + "/"); pg.wait_for_selector("#heroQ"); pg.fill("#heroQ", "Which public BioProjects are from Malaysia?"); pg.press("#heroQ", "Enter"); pg.wait_for_selector("#msgs .msg.a .cite")
    t = pg.inner_text("#msgs .msg.a:last-child"); print("AI cites BioProjects:", "PRJNA1312993" in t or "PRJEB104518" in t)
    # ---- mobile + dark ----
    pg.click("#closeDrawer"); pg.click("#themeBtn"); pg.evaluate("document.querySelector('.mapband').scrollIntoView()"); pg.wait_for_timeout(600); pg.screenshot(path=out + "home-map-dark.png")
    pg.click("#themeBtn")
    m = b.new_page(viewport={"width": 390, "height": 844}); m.goto(U + "/"); m.wait_for_selector(".mapband #msvg .mk"); m.evaluate("document.querySelector('.mapband').scrollIntoView()"); m.wait_for_timeout(800); m.screenshot(path=out + "mobile-map.png")
    print("mobile overflow:", m.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"))
    b.close()
print("errors:", errs)
