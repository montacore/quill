"""Playwright-python test for reduced-motion + mobile contexts on landing page.
Run: python /app/tests/test_landing_motion.py
"""
import asyncio
import os
from playwright.async_api import async_playwright

URL = os.environ.get("FRONT_URL", "https://creator-hub-1294.preview.emergentagent.com/")

async def test_reduced_motion(browser):
    ctx = await browser.new_context(reduced_motion="reduce", viewport={"width": 1280, "height": 800})
    page = await ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    await page.goto(URL, wait_until="domcontentloaded", timeout=20000)
    await page.wait_for_timeout(800)
    fallback = await page.query_selector("[data-testid='three-backdrop-fallback']")
    orb = await page.query_selector("[data-testid='three-backdrop-orb']")
    # check animations off via computed style
    anims = await page.evaluate("""() => {
        const out = {};
        const g = document.querySelector('.quill-cta-glow');
        if (g) out.glow = getComputedStyle(g).animationName;
        const s = document.querySelector('.quill-shimmer');
        if (s) {
            const aft = getComputedStyle(s, '::after');
            out.shimmer_after = aft.animationName;
        }
        return out;
    }""")
    hero = await page.query_selector("[data-testid='hero-cta-btn']")
    can_hover = False
    if hero:
        try:
            await hero.hover(timeout=2000)
            can_hover = True
        except: pass
    print("[reduced_motion]")
    print("  fallback present:", fallback is not None)
    print("  orb present:", orb is not None, "(should be False)")
    print("  computed animations:", anims)
    print("  hero hover ok:", can_hover)
    print("  pageerrors:", errs)
    await ctx.close()

async def test_mobile(browser):
    ctx = await browser.new_context(
        viewport={"width": 414, "height": 896},
        is_mobile=True,
        has_touch=True,
        device_scale_factor=2,
        user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148",
    )
    page = await ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    await page.goto(URL, wait_until="domcontentloaded", timeout=20000)
    await page.wait_for_timeout(800)
    orb = await page.query_selector("[data-testid='three-backdrop-orb']")
    t0 = await page.evaluate("document.querySelector(\"[data-testid='three-backdrop-orb']\")?.style.transform || ''")
    await page.wait_for_timeout(1500)
    t1 = await page.evaluate("document.querySelector(\"[data-testid='three-backdrop-orb']\")?.style.transform || ''")
    hero_visible = await page.evaluate("""() => {
        const b = document.querySelector("[data-testid='hero-cta-btn']");
        if (!b) return false;
        const r = b.getBoundingClientRect();
        return r.width > 0 && r.height > 0;
    }""")
    print("[mobile 414x896]")
    print("  orb present:", orb is not None)
    print("  t0:", t0[:60])
    print("  t1:", t1[:60])
    print("  continuous motion:", t0 != t1 and bool(t0))
    print("  hero CTA visible:", hero_visible)
    print("  pageerrors:", errs)
    await ctx.close()

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        await test_reduced_motion(browser)
        await test_mobile(browser)
        await browser.close()

asyncio.run(main())
