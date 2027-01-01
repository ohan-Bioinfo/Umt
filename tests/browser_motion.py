import os
from playwright.sync_api import sync_playwright

U = "http://127.0.0.1:8796"
out = os.environ["TMPDIR"] + "/umt-motion/"
os.makedirs(out, exist_ok=True)
errs = []
X = "(() => { const e = document.querySelector('.l1'); return new DOMMatrix(getComputedStyle(e).transform).m41; })()"
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    # ---- normal motion, with video ----
    ctx = b.new_context(viewport={"width": 1280, "height": 800}, record_video_dir=out + "vid", record_video_size={"width": 1280, "height": 800})
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(U + "/"); pg.wait_for_selector(".ocean")
    print("motion class:", pg.evaluate("document.documentElement.classList.contains('motion')"), "| turtles in band:", pg.locator(".ocean .turtle").count())
    pg.evaluate("document.querySelector('.ocean').scrollIntoView({block:'center'})"); pg.wait_for_timeout(1200)
    x1 = pg.evaluate(X); pg.wait_for_timeout(2000); x2 = pg.evaluate(X)
    print("lane x moved:", round(x1, 1), "->", round(x2, 1), "| moving:", x1 != x2)
    print("running animations in band:", pg.evaluate("document.querySelector('.ocean').getAnimations({subtree:true}).filter(a=>a.playState==='running').length"))
    fl = lambda: pg.evaluate("new DOMMatrix(getComputedStyle(document.querySelector('.t1 .ff-a')).transform).b")
    f1 = fl(); pg.wait_for_timeout(700); f2 = fl(); print("flipper angle changes:", round(f1, 3), "->", round(f2, 3), "|", f1 != f2)
    pg.screenshot(path=out + "ocean.png")
    pg.wait_for_timeout(5000)
    pg.evaluate("window.scrollTo(0, 0)"); pg.wait_for_timeout(900)
    print("paused when offscreen:", pg.evaluate("document.querySelector('.ocean').classList.contains('off')"), "| playState:", pg.evaluate("document.querySelector('.ocean').getAnimations({subtree:true}).filter(a=>a.animationName==='swim').map(a=>a.playState)[0]"))
    pg.evaluate("document.querySelector('.ocean').scrollIntoView({block:'center'})"); pg.wait_for_timeout(900)
    print("resumes onscreen:", pg.evaluate("!document.querySelector('.ocean').classList.contains('off')"))
    # reveal: a card below the fold gets in-view class then cleans up
    print("svc hover lift works after reveal:", end=" ")
    pg.evaluate("document.querySelector('.svc').scrollIntoView({block:'center'})"); pg.wait_for_timeout(2200)
    print(pg.evaluate("!document.querySelector('.svc').classList.contains('rv')"))
    # map pings
    pg.goto(U + "/#/map"); pg.wait_for_selector("#msvg .mk"); print("map ping rings:", pg.locator("#msvg .ping").count())
    # AI drawer still answers (thinking turtle replaced)
    pg.goto(U + "/#/"); pg.wait_for_selector(".hero2"); pg.fill("#heroQ", "What sequencer was used?"); pg.press("#heroQ", "Enter"); pg.wait_for_selector("#msgs .msg.a .cite"); print("ask ok:", "NovaSeq" in pg.inner_text("#msgs"))
    # dark
    pg.click("#closeDrawer"); pg.click("#themeBtn"); pg.evaluate("document.querySelector('.ocean').scrollIntoView({block:'center'})"); pg.wait_for_timeout(900); pg.screenshot(path=out + "ocean-dark.png")
    ctx.close()
    # ---- reduced motion ----
    ctx2 = b.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
    pg2 = ctx2.new_page(); pg2.goto(U + "/"); pg2.wait_for_selector(".ocean"); pg2.wait_for_timeout(800)
    print("REDUCED: motion class:", pg2.evaluate("document.documentElement.classList.contains('motion')"), "| running animations in band:", pg2.evaluate("document.querySelector('.ocean').getAnimations({subtree:true}).filter(a=>a.playState==='running').length"), "| cards visible:", pg2.evaluate("getComputedStyle(document.querySelector('.svc')).opacity"))
    pg2.evaluate("document.querySelector('.ocean').scrollIntoView({block:'center'})"); pg2.wait_for_timeout(300); pg2.screenshot(path=out + "ocean-reduced.png")
    # ---- mobile ----
    pg3 = b.new_page(viewport={"width": 390, "height": 844}); pg3.goto(U + "/"); pg3.wait_for_selector(".ocean"); pg3.evaluate("document.querySelector('.ocean').scrollIntoView({block:'center'})"); pg3.wait_for_timeout(1200); pg3.screenshot(path=out + "ocean-mobile.png")
    print("mobile overflow:", pg3.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"))
    b.close()
print("errors:", errs)
