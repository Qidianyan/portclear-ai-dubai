# PortClear AI | Local trade desk

Build the English client before starting the server. FastAPI serves both the client and the API from one loopback origin. This prototype runs without accounts, uploaded customer records, hosted models or a remote service. Install dependencies first. Use a trusted local machine and anonymised documents.

## Start from this directory

Use Python 3.13 and a new environment. The checked lock records the exact versions used in acceptance.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r backend/requirements.lock
(cd frontend && npm ci && npm run build)
./start.sh
```

Open [the desk](http://127.0.0.1:8430). On Windows, activate the environment and run `python -m uvicorn main:app --port 8430 --no-access-log` from backend. For frontend development, start the API with `PORT=8427 ./start.sh` and run `npm ci && npm run dev` inside frontend. Build before starting FastAPI for single-origin use. Node 24 was tested.

## Judge walkthrough

Open the Shenzhen training file. The packing currency blocks duty. Select **Preview USD correction**. A USD 14,400 mainland scenario appears, verification remains open, and the original is retained. Export the JSON. Select **Restore original** and export again. In the queue, a line link opens the original text. Inspect & edit starts from that original. Delete the verification reference and rerun. The supplier comparison disappears. A new standalone analysis starts on each manual edit. Only the dedicated preview creates a parent-linked revision.

Select Shanghai for mass and terms conflicts, Ningbo for an unsupported origin claim, Mumbai for sensitive end use, Sohar for a heat-number mismatch and Alexandria for an expired reporting period. For the threshold exercise replace OM-035 with OM-053 in the Sohar example. Compare prior imports of 0 and 0.000001 tonnes. Enter importer-wide mass for the same calendar year. Files are never silently accumulated.

Custom input accepts pasted text and appended UTF-8 TXT or searchable PDF files in invoice-first order, each up to 2 MB and 20 PDF pages, with 60,000 characters combined. Use one commodity line, labelled values and horizontal bars or new lines. The six synthetic inputs are separate files in backend/examples. Names and IDs illustrate document structure and have no evidentiary value. For example:

```text
COMMERCIAL INVOICE
Goods: cold rolled non alloy steel coil
CN: 72091790 | Origin: CN | Destination: NL
Qty: 3 | Net: 51 t | Gross: 52 t
FOB Shanghai | Total: USD 40000
Freight: 1500 | Insurance: 100
PACKING LIST
Qty: 3 | NW 51000 kg | GW 52000 kg
```

Add Seller, Buyer, End use and an MTC with heat, grade and origin. For a conditional comparison add an OPERATOR REPORT with Installation, Period 2026, Verification ref, Direct, optional Indirect and SEFA. Intensities and SEFA are tCO₂e per tonne including applicable precursors. Selected Arabic and Chinese labels, Arabic-Indic digits and Arabic decimal separators are supported in labelled text. Use English or supported Chinese product descriptions. See the bilingual test for exact supported examples. Use dot decimals, optional comma thousands and explicit kg or metric tonnes. Use customs CIF for DDP. CIF and freight must cover the leg to Jebel Ali in one currency. The NL and AE destinations mean Rotterdam and UAE release. The ledger retains first observations alongside the full evidence list. Affected scenarios are withheld on unresolved inputs. Do not use bare tons, comma decimals or mixed currencies. Never rely on automatic field extraction without checking evidence. The bilingual PDF reader groups horizontal runs by baseline, uses marked direction and font mappings, and keeps digits in their original order. The decoder depends on the pinned pypdf 7.3.0 character map interface. Unmarked Arabic, rotated or overprinted runs and conflicting digit mappings can trigger manual review. Support was measured on Chromium prints only. Check the source and supply verified logical-order UTF-8 text. Clearly labelled columns with colons or equals signs can be separated after lost tab stops. Review the normalization record. No OCR, generic table reconstruction, multi-line allocation, current FX or statutory release.

## Architecture and acceptance

The execution graph is documents → tariff → carbon → policy → dossier. POST /api/run streams five NDJSON records. POST /api/read takes raw file bytes. GET /api/cases returns authored examples. A 20-unit tanh network trained at startup on short product descriptions ranks nine product families. Its score is uncalibrated. A deterministic catalogue and evidence rules constrain tax calculations. This is a limited decision-support system. It has no direct customs or registry connection. No separate language model or model-generated arithmetic.

The application keeps the bundle in browser and request memory. The local server does not intentionally persist documents or log request bodies. Downloaded files contain commercial evidence. Treat them as sensitive. Before any shared deployment add authentication, network restrictions, a hardened PDF worker, retention controls and current list feeds. The UN snapshot is a normalized name index with reference IDs, including aliases, without addresses or identity documents. To update from the [UN consolidated list](https://main.un.org/securitycouncil/en/content/un-sc-consolidated-list), inspect the trusted XML first and run `python3 backend/watch.py consolidated.xml`, restart and retest.

```sh
(cd backend && python3 -m pytest -q)
(cd frontend && npm ci && npm test && npx tsc --noEmit && npm run build)
```

For the browser suite, serve the built application, install Playwright and its Chromium binary in a test environment, then run `python3 check_browser.py http://127.0.0.1:8430`. This regenerates the Shenzhen evidence files under materials/evidence. Keep the suite separate from production documents.

JSON preserves structured fields and decimal strings. CSV is a two-column path/value ledger. XML uses PortClearDraft version 1.1 with path-addressed fields. Indices start at zero. CSV quotes formula-like strings defensively. Empty collections produce no flat rows. No file is an official EORI, customs declaration, accredited report or CBAM Registry upload. See the accompanying executive summary for provenance and calculation assumptions.

For 24 serial measurements against a warmed local server at port 8430, run `python3 benchmark.py`. The JSON log records all stage timings, the complete loopback request latency and decision figures. The timing exercise does not measure accuracy, throughput or production service levels.

## Reproduce the packaged checks

From code, install the backend lock. For optional browser checks install Playwright 1.65.0 and its Chromium binary. Run the commands below in the same environment. The harness starts one loopback worker, invokes the browser and timing checks and reaps the child in a finally block. Evidence is regenerated in the adjacent materials directory. Use an extracted copy to preserve the original evidence.

```sh
python3 -m pip install playwright==1.65.0
python3 -m playwright install chromium
python3 acceptance.py check_browser.py benchmark.py check_concurrency.py
python3 verify_receipt.py ../materials/evidence/Shenzhen_revision.json ../materials/evidence/Shenzhen.json
```

For optional rule reproduction, install openpyxl and Poppler (pdftotext). Run `python3 rebuild_rules.py /tmp/portclear-publications`. The script downloads the public Commission spreadsheets and UAE schedule only when absent, checks pinned file hashes, joins rows and compares the output with backend/rules.json. A changed publication stops the rebuild. Review the publication and effective date before revising pins. The UN refresh command accepts an optional second argument for a separate output index.

The verifier compares canonical hashes of four stages and the input, settings, rule and list references. It checks arithmetic and the single approved field change against the supplied parent. It does not prove issuer identity, creation time, legal authority or the authenticity of the source text. Retain the originals separately. The preview is a scenario, never a signed correction. All rules refer to the 2026 comparison year. A subsequent import year needs its own regulatory pack.

### Additional checks

Run `python3 evaluate_ranker.py` to reproduce the development comparison. Its 45 examples informed the accessory exclusions. Both the ranker and Jaccard results concern catalogue family retrieval only.

```sh
python3 acceptance.py check_matrix.py
python3 -m playwright install webkit
TEST_BROWSER=webkit python3 acceptance.py check_matrix.py
python3 -m pip install pytest-cov
(cd backend && python3 -m pytest -q --cov=. --cov-branch --cov-report=term-missing)
```

For runtime coverage, omit test modules from the per-file results. Browser and paired PDF checks run separately. The two browser matrix tests check six files at eight widths each, including modal overflow and a mobile correction and restore. These checks run on desktop browser engines. They do not substitute for phone testing.

See [the paired regression results](../materials/evidence/Benchmark.md) for the separate text and PDF outcomes. The 100 synthetic test bundles are distinct from the six interactive examples and the planned customer pilot.
