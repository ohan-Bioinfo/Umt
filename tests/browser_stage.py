import os
from playwright.sync_api import sync_playwright

U = "http://127.0.0.1:8796"
out = os.environ["TMPDIR"] + "/umt-stage/"
os.makedirs(out, exist_ok=True)
errs = []
# bright pixels on a canvas (alpha > 40) inside a box
PIX = """(a) => { const c = document.querySelector(a.sel), x = c.getContext('2d'), d = window.devicePixelRatio || 1;
  const im = x.getImageData(Math.max(0, a.x*d), Math.max(0, a.y*d), a.w*d, a.h*d).data; let n = 0, s = 0; for (let i = 3; i < im.length; i += 4) { if (im[i] > 40) { n++; s += im[i]; } } return [n, s]; }"""
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    ctx = b.new_context(viewport={"width": 1360, "height": 860}, record_video_dir=out + "vid", record_video_size={"width": 1360, "height": 860})
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(("pageerror", str(e))))
    pg.on("console", lambda m: errs.append(("console", m.text)) if m.type == "error" else None)
    pg.goto(U + "/"); pg.wait_for_selector("#stage canvas.fx"); pg.wait_for_timeout(1800)
    box = pg.locator("#stage").bounding_box(); print("stage box:", {k: round(v) for k, v in box.items()})
    W, H = box["width"], box["height"]
    drawn = pg.evaluate(PIX, dict(sel="#stage canvas.fx", x=0, y=0, w=int(W), h=int(H))); print("turtle pixels drawn:", drawn[0] > 3000, drawn[0])
    a = pg.evaluate(PIX, dict(sel="#stage canvas.fx", x=0, y=0, w=int(W), h=int(H))); pg.wait_for_timeout(500); c = pg.evaluate(PIX, dict(sel="#stage canvas.fx", x=0, y=0, w=int(W), h=int(H)))
    print("turtle animating (pixel sum changes):", a[1] != c[1], "| state:", pg.evaluate("SeqStage.state()"))
    # hover reveals letters: compare letter-brightness near a far corner before/after pointer moves there
    corner = dict(sel="#stage canvas.bg", x=int(W * 0.78), y=int(H * 0.62), w=120, h=120)
    before = pg.evaluate(PIX, corner)
    pg.mouse.move(box["x"] + W * 0.84, box["y"] + H * 0.68, steps=8); pg.wait_for_timeout(500)
    after = pg.evaluate(PIX, corner); print("letters light up under pointer:", before[0], "->", after[0], "|", after[1] > before[1] * 1.5)
    pg.screenshot(path=out + "hover-letters.png", clip=dict(x=box["x"], y=box["y"], width=W, height=H))
    # hover head -> tail along the turtle body: four different stages
    g = pg.evaluate("SeqStage.state().geom"); import math; seen = []
    def to_screen(u, v):
        c, s_ = math.cos(g["th"]), math.sin(g["th"]); return g["cx"] + g["S"] * (u * c - v * s_), g["cy"] + g["S"] * (u * s_ + v * c)
    for u in (0.72, 0.25, -0.15, -0.62):
        x, y = to_screen(u, 0); pg.mouse.move(box["x"] + x, box["y"] + y, steps=6); pg.wait_for_timeout(300); seen.append(pg.evaluate("SeqStage.state().stage"))
    print("stage head->tail:", seen, "| distinct:", len(set(seen)) == 4, "| hot on body:", pg.evaluate("document.querySelector('#stage').classList.contains('hot')"), "| card:", pg.inner_text(".stage-card").replace("\n", " | "))
    # shape checks: points inside a flipper tip and the head are 'inside'; far corner and the gap between flippers are not
    chk = lambda u, v: pg.evaluate("([u,v])=>SeqStage.inside(u,v)", [u, v])
    print("SHAPE inside head/flipper/tail:", chk(0.86, 0), chk(0.9, -0.92), chk(0.9, 0.92), chk(-0.7, 0.66), chk(-0.8, 0), "| outside gap/corner:", not chk(0.2, 0.85), not chk(-0.5, 0.95), not chk(1.2, 1.2))
    x, y = to_screen(0.2, 0.85); pg.mouse.move(box["x"] + x, box["y"] + y, steps=4); pg.wait_for_timeout(200); print("hot off-body (between flippers):", pg.evaluate("document.querySelector('#stage').classList.contains('hot')"))
    pg.screenshot(path=out + "hover-orb.png", clip=dict(x=box["x"], y=box["y"], width=W, height=H))
    # keyboard/touch path: click a step button
    pg.mouse.move(5, 5); pg.wait_for_timeout(300)
    pg.locator(".stage-steps button").nth(2).click(); pg.wait_for_timeout(200); print("step button selects:", pg.evaluate("SeqStage.state().stage") == 2, "| aria-pressed:", pg.locator(".stage-steps button").nth(2).get_attribute("aria-pressed"))
    # card values match the data
    print("card numbers from snapshot:", "7.25" in pg.inner_text(".stage-card") or "7.25" in pg.inner_text("#stage"))
    # auto cycle
    pg.mouse.move(5, 5); pg.wait_for_timeout(300); s0 = pg.evaluate("SeqStage.state().stage"); pg.mouse.move(400, 5); pg.wait_for_timeout(300)
    pg.evaluate("document.querySelector('.stage-steps button').blur()"); pg.wait_for_timeout(5600)
    print("auto-cycles when idle:", s0, "->", pg.evaluate("SeqStage.state().stage"))
    # pause offscreen
    pg.evaluate("document.querySelector('.resultband').scrollIntoView()"); pg.wait_for_timeout(800)
    print("paused offscreen:", pg.evaluate("!SeqStage.state().running"))
    pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(800); print("resumes onscreen:", pg.evaluate("SeqStage.state().running"))
    # route change stops it
    pg.goto(U + "/#/data"); pg.wait_for_selector("#pane table"); print("stopped on other route:", pg.evaluate("SeqStage.state()") is None)
    pg.goto(U + "/#/"); pg.wait_for_selector("#stage canvas.fx"); pg.wait_for_timeout(1500)
    # result band + dark
    pg.evaluate("document.querySelector('.resultband').scrollIntoView({block:'center'})"); pg.wait_for_timeout(800); pg.screenshot(path=out + "resultband.png")
    pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(500); pg.screenshot(path=out + "home-light.png")
    pg.click("#themeBtn"); pg.wait_for_timeout(400); pg.screenshot(path=out + "home-dark.png")
    ctx.close()
    # reduced motion
    c2 = b.new_context(viewport={"width": 1360, "height": 860}, reduced_motion="reduce"); q = c2.new_page(); q.goto(U + "/"); q.wait_for_selector("#stage canvas.fx"); q.wait_for_timeout(1200)
    st = q.evaluate("SeqStage.state()"); print("REDUCED: running:", st["running"], "| turtle still drawn:", q.evaluate(PIX, dict(sel="#stage canvas.fx", x=0, y=0, w=int(W), h=int(H)))[0] > 1000)
    bx = q.locator("#stage").bounding_box(); q.mouse.move(bx["x"] + W * 0.84, bx["y"] + H * 0.68, steps=5); q.wait_for_timeout(400)
    print("REDUCED: letters still reveal on hover:", q.evaluate(PIX, dict(sel="#stage canvas.bg", x=int(W * 0.78), y=int(H * 0.62), w=120, h=120))[1] > before[1] * 1.5)
    # mobile
    m = b.new_page(viewport={"width": 390, "height": 844}); m.goto(U + "/"); m.wait_for_selector("#stage canvas.fx"); m.wait_for_timeout(1500)
    m.evaluate("document.querySelector('#stage').scrollIntoView({block:'start'})"); m.wait_for_timeout(600); m.screenshot(path=out + "mobile.png")
    print("mobile overflow:", m.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"))
    b.close()
print("errors:", errs)
