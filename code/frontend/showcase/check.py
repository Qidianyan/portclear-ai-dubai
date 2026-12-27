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
        page.set_default_timeout(30000)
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
        page.add_init_script(
            "const Constructor=window.Worker;window.Worker=class extends Constructor{constructor(...a){super(...a);window.testWorker=this}}"
        )
        page.goto(url)
        ready = ".receipt button:enabled"
        page.wait_for_selector(ready)
        evidence["local_ready_ms"] = round(page.evaluate("performance.now()"))
        assert "19e24cfff953" in page.inner_text(".receipt")
        page.wait_for_function(
            "document.querySelector('.runtime').dataset.ready==='true'", timeout=120000
        )
        evidence["worker_ms"] = round(page.evaluate("performance.now()"))
        assert len(requests) >= 3 and not errors, (requests, errors)
        total = len(requests)
        evidence["loaded"] = [x.removeprefix(url) for x in requests]
        page.context.set_offline(True)

        def bounds():
            city = "desk"
            overflow = page.evaluate(
                """()=>[...document.querySelectorAll('html,body,header,nav,main,.case,.card,.receipt,.row,.issue,.settings,.lab,.switch,.inputs,dialog[open],.docline')].filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.className||e.tagName)"""
            )
            assert not overflow, (w, city, overflow)

        page.get_by_text("Try your documents", exact=True).click()
        page.wait_for_selector(".chain")
        for w in [1440, 1280, 1024, 820, 768, 600, 390, 320]:
            page.set_viewport_size({"width": w, "height": 840})
            bounds()
            if w in [1440, 390]:
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=out / f"{engine}-lab-{w}.png", full_page=True)
            page.get_by_text("D33 · ROI", exact=True).click()
            bounds()
            assert page.inner_text("#net") == "$300.00"
            assert page.inner_text("#exposure") == "€25,911.48"
            if w in [1440, 390]:
                page.screenshot(path=out / f"{engine}-roi-{w}.png", full_page=True)
            page.locator(".roirow input").first.fill("40")
            assert page.inner_text("#net") == "$0.00"
            page.locator(".roirow input").first.fill("60")
            page.get_by_text("Try your documents", exact=True).click()
        evidence["lab_and_roi_widths"] = 8
        page.locator(".finding .line").first.click()
        assert "L5" in page.inner_text(".focusline")
        editor = page.locator("textarea")
        editor.fill(CASES[1][3].replace("V-26-841", "pending"))
        page.wait_for_selector(".lab .chain")
        page.get_by_text("D33 · ROI", exact=True).click()
        assert page.inner_text("#exposure") == "Withheld"
        assert page.inner_text("#net") == "$300.00"
        page.get_by_role("button", name="Review evidence", exact=True).click()
        evidence["withdrawal_keeps_capacity"] = True
        editor.fill("")
        assert page.locator(".vault .outline").is_disabled()
        editor.fill(
            CASES[1][3].replace("288,000.00", "317,549.53").replace("0.480", "0.5321")
        )
        page.locator(".lab .inputs input").nth(0).fill("81.7391")
        page.locator(".lab .inputs input").nth(1).fill("0.001")
        page.get_by_role("button", name="Preview USD correction").click()
        page.wait_for_selector(".lab .chain")
        with page.expect_download() as dl:
            page.locator(".vault .outline").click()
        obj = json.loads(dl.value.path().read_text())
        assert obj["tariff"]["mainland"] == "15877.48"
        evidence["custom_linked"] = verify(obj, obj["parent"])
        (out / f"{engine}-linked.json").write_text(json.dumps(obj, indent=2))
        box = page.locator("input[type=password]")
        phrase = os.urandom(16).hex()
        box.fill(phrase)
        with page.expect_download() as dl:
            page.locator(".vault .option").click()
        envelope = json.loads(dl.value.path().read_text())
        assert "source_text" not in envelope and envelope["format"].startswith(
            "PortClear-AES"
        )
        upload = page.locator("input[type=file]")

        def try_file(record, ok):
            upload.set_input_files(
                {
                    "name": "test.json",
                    "mimeType": "application/json",
                    "buffer": json.dumps(record).encode(),
                }
            )
            page.wait_for_function(
                "ok=>document.querySelector('#verification').textContent.startsWith(ok?'Replay verified':'Verification failed')",
                arg=ok,
            )

        try_file(envelope, True)
        box.fill(phrase + "x")
        try_file(envelope, False)
        box.fill(phrase)
        try_file(obj, True)
        obj["parent"]["tariff"]["mainland"] = "1"
        try_file(obj, False)
        obj["parent"]["tariff"]["mainland"] = None
        try_file(obj, True)
        obj["source_text"] += " altered"
        try_file(obj, False)
        evidence["verify"] = [
            "encrypted read",
            "wrong key rejected",
            "plain read",
            "parent change rejected",
            "source change rejected",
        ]
        if os.getenv("COMPARATOR"):
            rows = json.loads(Path(os.environ["COMPARATOR"]).read_text())
            results = []
            for row in rows:
                summary = page.evaluate(
                    """input=>new Promise(resolve=>{
                const w=window.testWorker;
                const handler=({data})=>{if(data.id!==-1)return;w.removeEventListener('message',handler);const r=data.result;
                resolve(!r?data.error:{receipt:r.dossier.receipt_sha256,values:[r.tariff.mainland,r.carbon.cost,r.carbon.supplier_cost??null,r.carbon.evidence_delta??null],decision:r.policy.status})};
                w.addEventListener('message',handler);w.postMessage({id:-1,input})})""",
                    row["args"],
                )
                results.append(
                    {
                        "name": row["name"],
                        "result": summary,
                        "match": summary
                        == {k: row[k] for k in ["receipt", "values", "decision"]},
                    }
                )
            (out / f"{engine}-comparison.json").write_text(
                json.dumps(results, indent=1)
            )
            evidence["parity"] = sum(r["match"] for r in results)
            print("Parity", len(results), evidence["parity"], flush=True)
            assert all(r["match"] for r in results)
        page.get_by_role("button", name="Case desk").click()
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
                        page.locator(".row .option").nth(j).click()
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
            page.locator(".evidence .outline").click()
            page.wait_for_selector(ready)
            if i == 1:
                page.locator(".row .option").first.click()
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
        assert len(requests) == total and not errors and evidence["downloads"] == 78, (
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
