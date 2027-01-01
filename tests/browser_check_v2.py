import os
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8796"
OUT = Path(os.environ["TMPDIR"]) / "umt-shots2"
OUT.mkdir(exist_ok=True)
tok = (Path(os.environ["TMPDIR"]) / "umt-scratch-data" / ".admin_token").read_text().strip()
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    ctx = b.new_context(viewport={"width": 1360, "height": 900}, color_scheme="dark")  # OS says dark: hub must still start light
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(("pageerror", str(e))))
    pg.on("console", lambda m: errs.append(("console", m.text)) if m.type == "error" else None)
    pg.on("response", lambda r: errs.append((r.status, r.url)) if r.status >= 400 else None)
    pg.goto(BASE); pg.wait_for_selector(".hero2")
    print("THEME:", pg.evaluate("document.documentElement.dataset.theme"))
    print("SERVICE CARDS:", pg.locator(".svc").count(), "| ROWS:", pg.locator(".rows a").count(), "| NAV LINKS:", pg.locator("#nav a").count(), "| SVG plot dots:", pg.locator(".fp circle").count())
    pg.screenshot(path=str(OUT / "1-overview-light.png"))
    print("WA hero href:", pg.locator(".sec-head a.wa").get_attribute("href")[:60])
    for r in ("news", "map", "grants", "ongoing", "submit"):
        pg.goto(f"{BASE}/#/{r}"); pg.wait_for_timeout(500)
        if r == "news": pg.wait_for_selector("#nbody .news li", timeout=30000)
        if r == "map": pg.wait_for_selector("#msvg .mk")
        pg.screenshot(path=str(OUT / f"2-{r}.png"), full_page=True)
    pg.goto(BASE + "/#/news"); pg.wait_for_selector("#nbody .news li", timeout=30000)
    print("NEWS items:", pg.locator("#nbody .news li").count(), "| share link:", pg.locator("#nbody .news a[title]").first.get_attribute("href")[:40])
    pg.click("#nt [data-s=malaysia]"); pg.wait_for_selector("#nbody .news li", timeout=30000); print("MY news items:", pg.locator("#nbody .news li").count())
    # map: click place 1, zoom peninsular
    pg.goto(BASE + "/#/map"); pg.wait_for_selector("#msvg .mk"); pg.click("#places li[data-i='0']")
    print("MAP markers:", pg.locator("#msvg .mk").count(), "selected:", pg.locator("#places li.sel").count())
    pg.click("#mv [data-v=pen]"); print("viewBox:", pg.get_attribute("#msvg", "viewBox")); pg.screenshot(path=str(OUT / "3-map-peninsular.png"))
    # grants filter
    pg.goto(BASE + "/#/grants"); pg.wait_for_selector("#gc .card"); print("GRANTS:", pg.locator("#gc .card").count())
    pg.click("#gt [data-s=malaysia]"); print("GRANTS malaysia:", pg.locator("#gc .card").count())
    # submit data with a mean-name XSS probe in notes is blocked? use site name probe
    pg.goto(BASE + "/#/submit"); pg.wait_for_selector("#sf")
    for k, v in dict(name="Tester", email="t@umt.edu.my", sample_id="RD-777", site="Pulau Redang <img src=x onerror=window.__x=1>", collected="2026-05", lat="5.7834", lon="103.0141", storage="lab server", notes="permit ok").items():
        pg.fill(f"#sf [name={k}]", v)
    pg.click("#ssub"); pg.wait_for_selector("text=Submission received"); ref = pg.inner_text("#sarea b"); print("SUB REF:", ref, "|", pg.inner_text("#sarea .note"))
    pg.goto(BASE + "/#/data"); pg.wait_for_selector("#pane table"); pg.click("[data-t=subs]"); print("before approval:", pg.inner_text("#pane")[:50].replace("\n", " "))
    # reviewer approve
    pg.goto(BASE + "/#/"); pg.evaluate("t=>sessionStorage.setItem('umt-token',t)", tok)
    pg.goto(BASE + "/#/review"); pg.wait_for_selector("text=Data submissions"); pg.click(f"[data-ref={ref}][data-s=approved]"); pg.wait_for_timeout(600)
    pg.goto(BASE + "/#/data"); pg.wait_for_selector("#pane table"); pg.click("[data-t=subs]"); print("after approval rows:", pg.locator("#pane tbody tr").count(), "| xss flag:", pg.evaluate("window.__x"))
    pg.goto(BASE + "/#/map"); pg.wait_for_selector("#msvg .mk"); print("MAP markers after approval:", pg.locator("#msvg .mk").count()); pg.screenshot(path=str(OUT / "4-map-with-submission.png"))
    # track
    pg.goto(BASE + "/#/track"); pg.wait_for_selector("#tf"); pg.fill("#tf [name=ref]", ref); pg.fill("#tf [name=email]", "t@umt.edu.my"); pg.click("#tf button"); pg.wait_for_selector("#tres .st"); print("TRACK:", pg.inner_text("#tres .st"))
    # AI about the map/grants
    pg.goto(BASE + "/#/grants"); pg.wait_for_selector("#gAsk"); pg.click("#gAsk"); pg.wait_for_selector("#msgs .msg.a .cite"); print("AI grants:", pg.inner_text("#msgs .msg.a:last-child")[:160].replace("\n", " | "))
    pg.screenshot(path=str(OUT / "5-ai-grants.png"))
    # proposals: grants in check
    pg.click("#closeDrawer"); pg.goto(BASE + "/#/proposals"); pg.wait_for_selector("#pf")
    pg.fill("#pf [name=title]", "Conservation genomics of green turtles"); pg.fill("#pf [name=aims]", "Species conservation using genome data to guide breeding."); pg.wait_for_selector("#pcheck .ring", timeout=6000)
    print("PROPOSAL funders:", pg.locator("#pcheck a[href^='https']").count())
    # dark and mobile
    pg.click("#themeBtn"); pg.goto(BASE + "/#/map"); pg.wait_for_selector("#msvg .mk"); pg.screenshot(path=str(OUT / "6-map-dark.png"))
    pg.click("#themeBtn"); pg.set_viewport_size({"width": 390, "height": 800}); pg.goto(BASE + "/#/"); pg.wait_for_selector(".hero2"); pg.screenshot(path=str(OUT / "7-mobile.png"), full_page=True)
    print("mobile horizontal overflow:", pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"))
    b.close()
print("ERRORS:", errs)
