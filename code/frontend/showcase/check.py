"""Exercise the real extracted Pages bundle from an isolated loopback subdirectory."""

import hashlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright
from prepare import CASES, choices, reference, scenario

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from verify_receipt import verify

assert __debug__
engine = os.getenv("TEST_BROWSER", "chromium")
out = Path(sys.argv[2]).resolve()
out.mkdir(exist_ok=True, parents=True)
evidence = {"browser": engine, "layouts": 0, "downloads": 0, "errors": []}
errors = evidence["errors"]


def check(url):
    with sync_playwright() as p:
        b = getattr(p, engine).launch(
            args=["--disable-gpu"] if engine == "chromium" else []
        )
        evidence["version"] = b.version
        page = b.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(5500)
        page.on(
            "console", lambda m: errors.append(m.text) if m.type == "error" else None
        )
        page.on("pageerror", lambda x: errors.append(str(x)))
        page.on("requestfailed", lambda r: errors.append(r.url))
        requests = []

        def record(r):
            requests.append(r.url)
            if not r.url.startswith(url) or r.status != 200:
                errors.append([r.status, r.url])

        page.on("response", record)
        page.goto(url)
        ready = ".receipt button:enabled"
        page.wait_for_selector(ready)
        evidence["local_ready_ms"] = round(page.evaluate("performance.now()"))
        assert "19e24cfff953" in page.inner_text(".receipt")
        assert len(requests) == 3 and not errors, (requests, errors)
        evidence["loaded"] = [x.removeprefix(url) for x in requests]
        page.context.set_offline(True)

        def bounds():
            overflow = page.evaluate(
                """()=>[...document.querySelectorAll('html,body,header,nav,main,.case,.card,.receipt,.row,.issue,.settings,dialog[open],.docline')].filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.className||e.tagName)"""
            )
            assert not overflow, (w, city, overflow)

        for w in [1440, 1280, 1024, 820, 768, 600, 390, 320]:
            page.set_viewport_size({"width": w, "height": 850})
            for i, (city, _, port, raw) in enumerate(CASES):
                page.locator(".case").nth(i).click()
                page.wait_for_selector(ready)
                if i == 1 and w in [1440, 390]:
                    page.evaluate("window.scrollTo(0,0)")
                    page.screenshot(path=out / f"{engine}-{w}.png", full_page=True)
                page.locator("summary").click()
                bounds()
                page.locator("summary").click()
                page.locator(".row .line").first.click()
                n = choices[port][0][1]
                assert (
                    page.locator(".focused span").inner_text()
                    == raw.splitlines()[n - 1]
                )
                bounds()
                page.get_by_role("button", name="Close", exact=True).click()
                evidence["layouts"] += 1
        for i, (city, _, port, raw) in enumerate(CASES):
            w = 390 if engine == "webkit" else 1280
            page.set_viewport_size({"width": w, "height": 850})
            page.locator(".case").nth(i).click()
            last = 0
            parents = {}
            for mask in range(1 << len(choices[port])):
                for j in range(len(choices[port])):
                    if (mask ^ last) & (1 << j):
                        page.locator(".option").nth(j).click()
                last = mask
                for prior in ["0", "0.000001"] if port == "OMSOH" else ["0"]:
                    if prior != "0":
                        page.locator(".prior").click()
                    for q, price in enumerate(["75.36", "75.28", "82.32"]):
                        page.locator(".price").nth(q).click()
                        page.wait_for_selector(ready)
                        bounds()
                        if evidence["downloads"] % 8 == 0 and evidence["downloads"]:
                            time.sleep(1.15)
                        with page.expect_download() as dl:
                            page.locator(ready).click()
                        record = json.loads(dl.value.path().read_text())
                        expected = reference(raw, port, mask, price, prior)
                        assert record["showcase"]["input"] == scenario(raw, port, mask)
                        assert (
                            record["documents"]["sha256"]
                            == hashlib.sha256(
                                record["showcase"]["input"].encode()
                            ).hexdigest()
                        )
                        for k, v in expected.items():
                            for f, value in v.items():
                                if f != "created":
                                    assert record[k][f] == json.loads(
                                        json.dumps(value, default=str)
                                    ), (city, mask, q, prior, k, f, record[k][f], value)
                        verify(
                            record,
                            parents.get((mask - 1, price))
                            if port == "CNSZX" and mask & 1
                            else None,
                        )
                        parents[mask, price] = record
                        assert record["dossier"]["reference"] in page.inner_text(
                            ".receipt"
                        )
                        for name, n, symbol in [
                            ("duty", record["tariff"]["mainland"], "$"),
                            ("default", record["carbon"]["cost"], "€"),
                            ("supplier", record["carbon"].get("supplier_cost"), "€"),
                        ]:
                            rendered = page.locator(f"[data-id={name}]").inner_text()
                            assert rendered == (
                                symbol + f"{float(n):,.2f}"
                                if n is not None
                                else "Out of route"
                                if city == "Ningbo" and name != "duty"
                                else "Withheld"
                            ), (city, name, n, rendered)
                        evidence["downloads"] += 1
                    if prior != "0":
                        page.locator(".prior").click()
            page.locator(".outline").click()
            page.wait_for_selector(ready)
            if i == 1:
                page.locator(".option").first.click()
                page.wait_for_selector(ready)
                assert "19e24cfff953 → 6daf44141e42" in page.inner_text(".receipt")
                page.locator(".row .line").first.click()
                assert "EUR" in page.inner_text(
                    ".focused del"
                ) and "USD" in page.inner_text(".focused span")
                page.keyboard.press("Escape")
                page.get_by_role("button", name="Restore original").click()
                page.wait_for_selector(ready)
                assert (
                    "19e24cfff953" in page.inner_text(".receipt")
                    and page.inner_text("[data-id=duty]") == "Withheld"
                )
                page.get_by_role("button", name="Remove verification").click()
                assert (
                    page.inner_text("[data-id=supplier]") == "Withheld"
                    and page.inner_text("[data-id=default]") == "€28,311.91"
                )
        assert len(requests) == 3 and not errors and evidence["downloads"] == 78, (
            requests,
            errors,
        )
        b.close()


with tempfile.TemporaryDirectory() as folder:
    target = Path(folder) / "portclear-ai-dubai"
    source = Path(sys.argv[1])
    if source.is_dir():
        import shutil

        shutil.copytree(source, target)
    else:
        with zipfile.ZipFile(source) as z:
            assert not z.testzip()
            z.extractall(target)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}/portclear-ai-dubai/"
    worker = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "http.server",
            str(port),
            "--bind",
            "127.0.0.1",
            "--directory",
            folder,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print("Worker", worker.pid, port, flush=True)
    try:
        for _ in range(100):
            assert worker.poll() is None
            try:
                with urllib.request.urlopen(url, timeout=1) as r:
                    assert r.status == 200
                break
            except OSError:
                time.sleep(0.05)
        else:
            raise RuntimeError("Not ready")
        check(url)
    finally:
        if worker.poll() is None:
            worker.terminate()
        try:
            worker.wait(timeout=5)
        except subprocess.TimeoutExpired:
            worker.kill()
            worker.wait()
        with socket.socket() as sock:
            assert sock.connect_ex(("127.0.0.1", port)) != 0
        print("Reaped", worker.pid, "port closed", port, flush=True)
        evidence.update(pid=worker.pid, closed_port=port)
        print(evidence, flush=True)
(out / f"{engine}.json").write_text(json.dumps(evidence, indent=2) + "\n")
