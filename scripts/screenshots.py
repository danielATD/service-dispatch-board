"""Take the README screenshots of the board (needs: pip install playwright; playwright install chromium)."""
import os
import pathlib

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = (ROOT / "docs" / "index.html").resolve().as_uri()

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM")) if os.environ.get("CHROMIUM") else p.chromium.launch()
    for width, height, name in [(1440, 900, "board-1440"), (390, 844, "board-390")]:
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.goto(PAGE)
        page.wait_for_timeout(400)
        page.screenshot(path=str(ROOT / "docs" / f"{name}.png"), full_page=True)
        page.close()
    browser.close()
print("done")
