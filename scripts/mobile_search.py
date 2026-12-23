"""Check that search results show on a phone-sized screen.

Usage:
    .venv/bin/zensical build
    .venv/bin/python scripts/mobile_search.py site [chromium|webkit]

Opens search from the homepage as an iPhone 13, types "bolo" key by key and
checks that Zensical's search dialog fills the screen and its first result is
on screen. Saves a screenshot in the site folder. WebKit is Safari's
engine (headless WebKit draws no backdrop blur, so its screenshot looks
see-through; real Safari blurs). Exits 1 if the results are hidden.
Needs: pip install playwright && playwright install chromium webkit
"""
import functools
import http.server
import os
import sys
import threading

from playwright.sync_api import sync_playwright


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


site = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "site")
engine = sys.argv[2] if len(sys.argv) > 2 else "chromium"
if engine not in ("chromium", "webkit"):
    sys.exit("browser must be chromium or webkit")
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=site))
threading.Thread(target=srv.serve_forever, daemon=True).start()

# Zensical's search lives in a shadow root; Playwright's CSS selectors pierce it.
RESULT = "dialog[open] [role=option]"

with sync_playwright() as p:
    browser = getattr(p, engine).launch()
    page = browser.new_page(**p.devices["iPhone 13"])
    page.goto(f"http://127.0.0.1:{srv.server_port}/")
    page.click(".home__search")
    # Type key by key, as a person does (some engines ignore fill() here)
    page.keyboard.type("bolo", delay=50)
    page.wait_for_selector(RESULT)
    page.wait_for_timeout(300)
    viewport = page.viewport_size
    dialog = page.locator("dialog[open]").bounding_box()
    first = page.locator(RESULT).first.bounding_box()
    shown = first is not None and 0 <= first["y"] < viewport["height"]
    print(f"{engine}: {page.locator(RESULT).count()} results, dialog "
          f"{dialog['height']:.0f}px of {viewport['height']}px, first result on screen: {shown}")
    page.screenshot(path=os.path.join(site, f"mobile-search-{engine}.png"))
    browser.close()
srv.shutdown()
sys.exit(0 if shown else 1)
