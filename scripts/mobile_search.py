"""Check that search results show on a phone-sized screen.

Usage:
    .venv/bin/mkdocs build -d /tmp/recipes-site
    .venv/bin/python scripts/mobile_search.py /tmp/recipes-site [chromium|webkit]

Searches for "bolo" as an iPhone 13, twice: as the site is, and with the old
header blur forced back on (which hid the results). Screenshots are saved next
to the site folder. WebKit is Safari's engine. Exits 1 if results are hidden on the current site.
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
out_dir = os.path.dirname(site)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=site))
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_port}/"

# Re-applies the old behaviour: blur kept on the header while search is open.
REVERT = ('[data-md-toggle="search"]:checked ~ .md-header'
          '{backdrop-filter:blur(20px)!important;-webkit-backdrop-filter:blur(20px)!important}')

FIRST_RESULT_IN_PANEL = """e => {
  const r = e.getBoundingClientRect();
  const p = document.querySelector(".md-search__inner").getBoundingClientRect();
  return r.top < p.bottom;
}"""

ok = True
with sync_playwright() as p:
    browser = getattr(p, engine).launch()
    for name, css in [("with-fix", None), ("without-fix", REVERT)]:
        page = browser.new_page(**p.devices["iPhone 13"])
        page.goto(url)
        if css:
            page.add_style_tag(content=css)
        page.click('label[for="__search"]')
        # Type key by key: WebKit ignores fill() for Material's search (no key events)
        page.locator(".md-search__input").press_sequentially("bolo", delay=50)
        page.wait_for_selector(".md-search-result__item", state="attached")
        page.wait_for_timeout(500)
        items = page.locator(".md-search-result__item")
        panel = page.locator(".md-search__inner").bounding_box()
        shown = items.first.evaluate(FIRST_RESULT_IN_PANEL)
        print(f"{engine} {name}: {items.count()} results, panel {panel['height']:.0f}px "
              f"of {page.viewport_size['height']}px, first result on screen: {shown}")
        page.screenshot(path=os.path.join(out_dir, f"mobile-search-{engine}-{name}.png"))
        if css is None and not shown:
            ok = False
        page.close()
    browser.close()
srv.shutdown()
sys.exit(0 if ok else 1)
