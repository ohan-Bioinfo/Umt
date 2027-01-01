import os, json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8796"
OUT = Path(os.environ["TMPDIR"]) / "umt-shots"
OUT.mkdir(exist_ok=True)
tok = (Path(os.environ["TMPDIR"]) / "umt-scratch-data" / ".admin_token").read_text().strip()
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1360, "height": 900})
    pg.on("console", lambda m: errs.append(("console", m.text)) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(("pageerror", str(e))))
    pg.on("response", lambda r: errs.append(("http", r.status, r.url)) if r.status >= 400 and "/api/admin/queue" not in r.url else None)
    pg.goto(BASE); pg.wait_for_selector(".hero2")
    pg.screenshot(path=str(OUT / "1-overview.png"))
    # AI ask from hero
    pg.fill("#heroQ", "How inbred are wild versus captive turtles?"); pg.press("#heroQ", "Enter")
    pg.wait_for_selector("#drawer.open .msg.a .cite")
    print("ASK:", pg.inner_text("#msgs .msg.a:last-child")[:220].replace("\n", " | "))
    pg.screenshot(path=str(OUT / "2-ask.png"))
    pg.click("#closeDrawer")
    # analysis + live triage + submit
    pg.goto(BASE + "/#/analysis"); pg.wait_for_selector("#rf")
    pg.fill("#rf [name=name]", "Test Student"); pg.fill("#rf [name=email]", "test@umt.edu.my")
    pg.fill("#rf [name=summary]", "I want to study inbreeding in captive turtles using their genomes")
    pg.wait_for_selector("#triage .pill.btnlike", timeout=5000)
    print("TRIAGE:", pg.inner_text("#triage")[:300].replace("\n", " | "))
    pg.screenshot(path=str(OUT / "3-analysis.png"), full_page=True)
    pg.click("#rsub"); pg.wait_for_selector("text=Request received")
    ref = pg.inner_text("#reqArea b"); print("REF:", ref)
    # data
    pg.goto(BASE + "/#/data"); pg.wait_for_selector("#pane table")
    pg.fill("#sq", "CH1"); pg.wait_for_timeout(200)
    print("DATA rows after search:", pg.locator("#pane tbody tr").count())
    pg.fill("#sq", ""); pg.screenshot(path=str(OUT / "4-data.png"))
    for t in ("datasets", "results", "lit"):
        pg.click(f"[data-t={t}]"); pg.wait_for_timeout(150); print("TAB", t, pg.locator("#pane tr, #pane li").count())
    # proposals
    pg.goto(BASE + "/#/proposals"); pg.wait_for_selector("#pf")
    pg.fill("#pf [name=name]", "Test Student"); pg.fill("#pf [name=email]", "test@umt.edu.my"); pg.fill("#pf [name=title]", "Inbreeding in captive green turtles")
    pg.fill("#pf [name=aims]", "We will compare runs of homozygosity between wild and captive green turtles to measure inbreeding.")
    pg.wait_for_selector("#pcheck .ring", timeout=5000)
    pg.screenshot(path=str(OUT / "5-proposals.png"), full_page=True)
    pg.click("[data-submit='0']"); pg.wait_for_selector("text=Draft saved"); pref = pg.inner_text("#parea b"); print("PREF:", pref)
    # track request
    pg.goto(BASE + "/#/track"); pg.wait_for_selector("#tf")
    pg.fill("#tf [name=ref]", ref); pg.fill("#tf [name=email]", "test@umt.edu.my"); pg.click("#tf button"); pg.wait_for_selector("#tres .st")
    print("TRACK:", pg.inner_text("#tres .st"))
    # reviewer with wrong token then right token
    pg.goto(BASE + "/#/review"); pg.wait_for_selector("#kf")
    pg.fill("#kf [name=t]", "wrong"); pg.click("#kf button"); pg.wait_for_selector("#kmsg .err"); print("WRONG TOKEN:", pg.inner_text("#kmsg"))
    pg.fill("#kf [name=t]", tok); pg.click("#kf button"); pg.wait_for_selector("text=Reviewer queue")
    pg.click(f"[data-ref={ref}][data-s=under_review]"); pg.wait_for_selector(f"[data-ref={ref}][data-s=approved]")
    pg.screenshot(path=str(OUT / "6-review.png"), full_page=True)
    # track again
    pg.goto(BASE + "/#/track"); pg.wait_for_selector("#tf")
    pg.fill("#tf [name=ref]", ref); pg.fill("#tf [name=email]", "test@umt.edu.my"); pg.click("#tf button"); pg.wait_for_selector("#tres .st")
    print("TRACK after review:", pg.inner_text("#tres .st"))
    # team + dark + mobile
    pg.goto(BASE + "/#/team"); pg.wait_for_selector(".card h3")
    pg.click("#themeBtn"); pg.goto(BASE + "/#/"); pg.wait_for_selector(".hero2"); pg.screenshot(path=str(OUT / "7-dark.png"))
    pg.set_viewport_size({"width": 390, "height": 800}); pg.wait_for_timeout(200); pg.screenshot(path=str(OUT / "8-mobile.png"))
    # XSS probe: name with html must render as text
    b.close()
print("ERRORS:", errs)
print("SHOTS:", sorted(x.name for x in OUT.iterdir()))
