"""Exercise every example at each viewport on a selected installed Playwright engine."""

import json
import os
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from verify_receipt import verify

url = sys.argv[1]
engine = os.environ.get("TEST_BROWSER", "chromium")
root = Path(__file__).resolve().parents[1] / "materials/evidence"
widths = [1440, 1366, 1280, 1024, 820, 690, 390, 320]
with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
    browser = getattr(p, engine).launch(
        headless=True, args=["--disable-gpu"] if engine == "chromium" else []
    )
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(8000)
    page.goto(url)
    page.wait_for_selector(".actions button:enabled")
    rows = []
    for w in widths:
        page.set_viewport_size({"width": w, "height": 800})
        for i in range(6):
            page.locator(".case").nth(i).click()
            page.wait_for_selector(".actions button:enabled")
            label = page.locator(".case.picked").inner_text()
            for sel in [
                "body",
                ".decision",
                ".cost",
                ".issues",
                ".panel.input",
                ".panel.trace",
            ]:
                assert page.locator(sel).evaluate(
                    "e=>e.scrollWidth<=e.clientWidth+1"
                ), (engine, w, label, sel)
            for stage in [0, 1, 2, 3, 4] if w in (320, 1440) else [2]:
                page.locator(".stage").nth(stage).click()
                page.wait_for_selector("dialog[open]")
                assert page.locator("dialog").evaluate(
                    "e=>e.scrollWidth<=e.clientWidth+1"
                ), (engine, w, label, stage)
                page.locator("dialog .close").click()
            rows.append(
                {
                    "width": w,
                    "label": label,
                    "decision": page.locator(".decision>b").inner_text(),
                }
            )
    page.locator(".case").nth(1).click()
    page.get_by_text("Preview USD correction").click()
    page.get_by_text("Restore original").wait_for()
    assert "14,400.00" in page.locator(".ledger").inner_text()
    page.get_by_text("Restore original").click()
    page.wait_for_selector(".actions button:enabled")
    with page.expect_download() as dl:
        page.get_by_text("JSON", exact=True).click()
    dest = Path(tmp) / "desk.json"
    dl.value.save_as(dest)
    code = verify(json.loads(dest.read_text()))
    assert code == verify(json.loads((root / "Shenzhen.json").read_text()))
    assert not errors, errors
    (root / (engine + "_matrix.json")).write_text(
        json.dumps(
            {
                "browser": engine,
                "version": browser.version,
                "results": rows,
                "original": code,
            },
            indent=2,
        )
    )
    print(
        engine,
        browser.version,
        len(rows),
        "layouts, modal navigation and mobile preview/restore/export passed",
    )
    browser.close()
