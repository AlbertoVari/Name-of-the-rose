#!/usr/bin/env python3
"""Real browser smoke test and responsive screenshots of a locally running package."""
import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--url", default="http://127.0.0.1:18080")
parser.add_argument("--output", type=Path, default=Path("dist/screenshots"))
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(args.url, wait_until="networkidle")
    page.get_by_role("heading", name="Understand what your banking code does.").wait_for(timeout=30000)
    page.screenshot(path=str(args.output / "overview-desktop.png"), full_page=True)
    page.get_by_text("Relationship graph", exact=True).click()
    page.get_by_role("heading", name="Relationship graph", exact=True).wait_for()
    page.screenshot(path=str(args.output / "graph-desktop.png"), full_page=True)
    page.get_by_text("Runtime evidence", exact=True).click()
    page.get_by_role("heading", name="Runtime evidence", exact=True).wait_for()
    page.screenshot(path=str(args.output / "runtime-desktop.png"), full_page=True)
    page.get_by_text("Overview", exact=True).click()
    page.get_by_role("heading", name="Understand what your banking code does.").wait_for()
    page.set_viewport_size({"width": 390, "height": 844})
    page.screenshot(path=str(args.output / "overview-mobile.png"), full_page=True)
    assert not errors, errors
    assert not page.locator('[data-testid="stException"]').count(), "Streamlit exception displayed"
    browser.close()
print("Desktop/mobile browser smoke tests passed; screenshots saved.")
