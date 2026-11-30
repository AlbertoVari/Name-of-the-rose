#!/usr/bin/env python3
"""Real browser smoke test and responsive screenshots of a locally running package."""
import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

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
    chart = page.get_by_test_id("stGraphVizChart")
    expect(chart.locator("svg g.node").first).to_be_visible(timeout=30000)
    expect(chart.locator("svg g.edge").first).to_be_visible()
    page.screenshot(path=str(args.output / "graph-desktop.png"), full_page=True)
    page.get_by_text("Runtime evidence", exact=True).click()
    page.get_by_role("heading", name="Runtime evidence", exact=True).wait_for()
    expect(page.get_by_test_id("stDataFrame").first).to_be_visible()
    expect(page.get_by_role("heading", name="Observed transaction output", exact=True)).to_be_visible()
    page.screenshot(path=str(args.output / "runtime-desktop.png"), full_page=True)
    page.get_by_text("Copilot workspace", exact=True).click()
    expect(page.get_by_role("heading", name="Copilot workspace", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Ask selected agent", exact=True)).to_be_disabled()
    expect(page.get_by_text("Configure a model to enable agent answers.", exact=False)).to_be_visible()
    page.screenshot(path=str(args.output / "agent-setup-desktop.png"), full_page=True)
    assert not page.locator('[data-testid="stException"]').count(), "Streamlit exception displayed"
    # A fresh narrow session checks the actual mobile entry state, rather than
    # racing the sidebar's responsive transition after a desktop resize.
    mobile = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    mobile.on("pageerror", lambda error: errors.append(str(error)))
    mobile.goto(args.url, wait_until="networkidle")
    expect(mobile.get_by_role("heading", name="Understand what your banking code does.")).to_be_visible(timeout=30000)
    expect(mobile.get_by_test_id("stSidebar")).to_have_attribute("data-collapsed", "true")
    expect(mobile.get_by_test_id("stMetric")).to_have_count(4)
    mobile.screenshot(path=str(args.output / "overview-mobile.png"), full_page=True)
    mobile.get_by_role("button", name="Expand sidebar", exact=True).click()
    expect(mobile.get_by_test_id("stSidebar")).to_have_attribute("data-collapsed", "false")
    mobile.get_by_text("Rules & actions", exact=True).click()
    mobile.get_by_role("button", name="Collapse sidebar", exact=True).click()
    expect(mobile.get_by_role("heading", name="Rules & actions", exact=True)).to_be_visible()
    expect(mobile.get_by_test_id("stSidebar")).to_have_attribute("data-collapsed", "true")
    mobile.get_by_role("button", name="Expand sidebar", exact=True).click()
    mobile.get_by_text("Copilot workspace", exact=True).click()
    mobile.get_by_role("button", name="Collapse sidebar", exact=True).click()
    expect(mobile.get_by_role("heading", name="Copilot workspace", exact=True)).to_be_visible()
    expect(mobile.get_by_role("button", name="Ask selected agent", exact=True)).to_be_disabled()
    assert not mobile.locator('[data-testid="stException"]').count(), "Mobile Streamlit exception displayed"
    assert not errors, errors
    browser.close()
print("Desktop/mobile browser smoke tests passed; screenshots saved.")
