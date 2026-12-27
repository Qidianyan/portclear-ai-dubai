"""Run against the built application. Uses headless Chromium and a local temporary directory."""

import copy
import csv
import json
import sys
import tempfile
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright

from verify_receipt import verify

root = Path(__file__).resolve().parents[1] / "materials/evidence"
root.mkdir(parents=True, exist_ok=True)
with sync_playwright() as engine, tempfile.TemporaryDirectory() as temp:
    browser = engine.chromium.launch(args=["--disable-gpu"])
    page = browser.new_page()
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8429")
    page.wait_for_selector(".issue")
    for w, h in [
        (1440, 900),
        (1366, 768),
        (1280, 800),
        (1024, 768),
        (820, 1180),
        (690, 900),
        (390, 844),
        (320, 690),
    ]:
        page.set_viewport_size({"width": w, "height": h})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), w
        if w == 1366:
            page.screenshot(path=root / "Trade_desk.png", full_page=True)
    page.set_viewport_size({"width": 1400, "height": 900})
    page.locator(".stage").nth(2).click()
    assert "375.6888" in page.locator("dialog").inner_text()
    page.keyboard.press("Escape")
    for ext in ("json", "csv", "xml"):
        with page.expect_download() as dl:
            page.get_by_text(ext.upper(), exact=True).click()
        dl.value.save_as(root / ("Shenzhen." + ext))
    obj = json.loads((root / "Shenzhen.json").read_text())
    assert obj["carbon"]["evidence_delta"] == "25911.48"
    csvdata = dict(list(csv.reader((root / "Shenzhen.csv").open()))[1:])
    xml = {
        el.get("path"): el.text or ""
        for el in ET.parse(root / "Shenzhen.xml").getroot()
    }
    assert csvdata == xml and csvdata["carbon.evidence_delta"] == "25911.48"
    print("Equivalent export fields", len(xml))
    assert obj["tariff"]["mainland"] is None and obj["dossier"]["decision"] == "Hold"
    page.get_by_text("Preview USD correction").click()
    page.get_by_text("Restore original").wait_for()
    with page.expect_download() as dl:
        page.get_by_text("JSON", exact=True).click()
    dl.value.save_as(root / "Shenzhen_revision.json")
    revised = json.loads((root / "Shenzhen_revision.json").read_text())
    assert (
        revised["dossier"]["receipt"]["revision"]["parent_sha256"]
        == obj["dossier"]["receipt_sha256"]
    )
    assert (
        revised["tariff"]["mainland"] == "14400.00"
        and revised["dossier"]["decision"] == "Review"
    )
    verify(revised, obj)
    bad = copy.deepcopy(revised)
    bad["tariff"]["mainland"] = "0.00"
    try:
        verify(bad, obj)
    except ValueError as e:
        assert str(e) == "stage data"
    else:
        raise AssertionError("Incorrect receipt accepted")
    page.screenshot(path=root / "Correction.png", full_page=True)
    page.get_by_text("Restore original").click()
    page.get_by_text("Preview USD correction").wait_for()
    page.pdf(
        path=root / "Shenzhen_report.pdf",
        format="A4",
        margin=dict.fromkeys(["top", "right", "bottom", "left"], "14mm"),
    )
    for i, value in [
        (0, "160000 vs 159800"),
        (2, "UAE extension"),
        (3, "Sensitive end use"),
        (4, "OM-035 vs OM-053"),
        (5, "9,168.95"),
        (1, "25,911.48"),
    ]:
        page.locator(".case").nth(i).click()
        page.get_by_text(value, exact=False).first.wait_for()
        page.wait_for_selector(".actions button:enabled")
    page.get_by_text("Inspect & edit").click()
    raw = page.locator("textarea").input_value()
    page.locator("textarea").fill(raw.replace("EUR", "USD"))
    assert page.locator(".actions button").first.is_disabled()
    page.locator(".run").click()
    page.get_by_text("no conflicts", exact=False).wait_for()
    page.get_by_text("Clear", exact=True).click()
    upload = page.locator("input[type=file]")
    upload.set_input_files(
        {
            "name": "invalid.pdf",
            "mimeType": "application/pdf",
            "buffer": b"%PDF-invalid",
        }
    )
    page.wait_for_selector("[role=alert]")
    pdf = browser.new_page()
    pdf.set_content('<pre style="font:13px monospace">' + escape(raw) + "</pre>")
    path = Path(temp) / "invoice.pdf"
    pdf.pdf(path=path)
    upload.set_input_files(path)
    page.locator(".run").click()
    page.locator(".hero").get_by_text("25,911.48", exact=False).wait_for()
    page.get_by_text("Assumptions", exact=True).click()
    page.locator("form input").first.fill("100")
    page.get_by_text("Recalculate").click()
    page.locator(".hero").get_by_text("34,383.60", exact=False).wait_for()
    page.get_by_text("Assumptions", exact=True).click()
    page.get_by_text("Q3 · 82.32").click()
    page.get_by_text("Recalculate").click()
    page.wait_for_selector(".actions button:enabled")
    assert "Q3 2026" in page.locator(".ledger").inner_text()
    page.locator(".issue button").first.click()
    assert "Currency EUR" in page.locator(".linebook").inner_text()
    page.keyboard.press("Escape")
    page.locator("textarea").fill(raw.replace("Verification ref", "Unverified"))
    page.locator(".run").click()
    page.get_by_text("Default mark-up effect").wait_for()
    page.locator("textarea").fill("A" * 60001)
    assert (
        page.locator("[role=alert]").is_visible() and page.locator(".run").is_disabled()
    )
    page.locator("textarea").fill("   ")
    assert page.locator(".run").is_disabled()
    page.locator("textarea").fill(raw)
    page.context.set_offline(True)
    page.locator(".run").click()
    page.wait_for_selector("[role=alert]")
    assert page.locator(".actions button").first.is_disabled()
    page.context.set_offline(False)
    page.locator(".run").click()
    page.wait_for_selector(".actions button:enabled")
    page.locator("textarea").fill(
        raw.replace("96,000", "50,000")
        .replace("96 MT", "50 MT")
        .replace("96000", "50000")
    )
    page.locator(".run").click()
    page.get_by_text("monitor year", exact=False).wait_for()
    assert page.locator(".ledger").inner_text().count("€0.00") == 2
    page.get_by_text("Assumptions", exact=True).click()
    page.locator("form input").last.fill("0.000001")
    page.get_by_text("Recalculate").click()
    page.get_by_text("Review full year", exact=False).wait_for()
    assert "€0.00" not in page.locator(".ledger").inner_text()
    page.set_viewport_size({"width": 390, "height": 844})
    page.screenshot(path=root / "Threshold.png", full_page=True)
    page.get_by_text("Clear", exact=True).click()
    page.locator("input[type=file]").set_input_files(
        [
            {
                "name": "invoice.txt",
                "mimeType": "text/plain",
                "buffer": raw.split("PACKING LIST")[0].encode(),
            },
            {
                "name": "append.txt",
                "mimeType": "text/plain",
                "buffer": ("PACKING LIST" + raw.split("PACKING LIST")[1]).encode(),
            },
        ]
    )
    page.locator(".run").click()
    page.wait_for_selector(".actions button:enabled")
    assert "USD" in page.locator(".decision").inner_text()
    assert not errors, errors
    browser.close()
    print(
        "PASS · 8 widths / 6 cases / trace / documents / rejected PDF / PDF import / recalculation / exports"
    )
