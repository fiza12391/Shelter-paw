"""Headless visual check: logged-in dashboard, desktop + mobile, light + dark.
Usage: python3 shot.py <base_url> <out_prefix>
Measures the donut SVG box and the h1 offset; prints console errors."""
import sys, re
sys.path.insert(0, "/home/hatch/.local/lib/python3.12/site-packages")
from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/")
OUT = sys.argv[2]

def login_and_shot(pw, width, theme, tag):
    import os
    from urllib.parse import urlparse
    browser = pw.chromium.launch(args=["--no-sandbox"])
    ctx_kwargs = {"viewport": {"width": width, "height": 900}}
    if os.environ.get("SHOT_PROXY"):
        u = urlparse(os.environ["SHOT_PROXY"])
        ctx_kwargs["proxy"] = {"server": f"{u.scheme}://{u.hostname}:{u.port}",
                               "username": u.username, "password": u.password}
    ctx = browser.new_context(**ctx_kwargs)
    if theme == "dark":
        ctx.add_init_script("localStorage.setItem('pc-theme','dark');")
    page = ctx.new_page()
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE + "/login")
    page.fill('input[name="email"]', "admin@shelter.local")
    page.fill('input[name="password"]', "admin123")
    page.click('form[action="/login"] button[type="submit"]')
    page.wait_for_url("**/dashboard**", timeout=15000)
    page.wait_for_timeout(800)
    # measurements
    donut = page.evaluate("""() => {
        const s = document.querySelector('.donut-wrap svg');
        if (!s) return null;
        const r = s.getBoundingClientRect();
        return {w: Math.round(r.width), h: Math.round(r.height)};
    }""")
    h1 = page.evaluate("""() => {
        const h = document.querySelector('.content h1') || document.querySelector('h1');
        if (!h) return null;
        const r = h.getBoundingClientRect();
        const cs = getComputedStyle(h);
        return {x: Math.round(r.left), padLeft: cs.paddingLeft, marginLeft: cs.marginLeft};
    }""")
    page.screenshot(path=f"{OUT}-{tag}.png", full_page=False)
    print(f"{tag}: donut={donut} h1={h1} console_errors={errors}")
    browser.close()
    return errors

with sync_playwright() as pw:
    login_and_shot(pw, 1280, "light", "dash-1280-light")
    login_and_shot(pw, 1280, "dark", "dash-1280-dark")
    login_and_shot(pw, 390, "light", "dash-390-light")
    login_and_shot(pw, 390, "dark", "dash-390-dark")
print("done")
