# PortClear AI

A local trade desk for reviewing one steel, aluminium or inverter line at a time. The reviewer can see which evidence supports each amount, try a reversible currency correction and export a linked receipt. The desk has no filing authority.

## Browser Interactive Showcase

The [static edition](code/frontend/showcase/README.md) supports six synthetic cases with line evidence, reversible scenarios and downloadable JSON receipts. It runs independently of FastAPI after the static build. Open Try your documents to paste an anonymised labelled shipment, edit the prior tonnage and price, or replay an encrypted correction offline once loaded. Use D33 ROI to model broker capacity separately from tax exposure. Searchable PDFs require the local application.

## Run locally

Use Python 3.13 and Node.js 24 on a trusted machine. The first install needs network access. The desk itself runs on loopback.

```sh
cd code
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r backend/requirements.lock
(cd backend && python3 -m pytest -q)
(cd frontend && npm ci && npm test && npm run build)
./start.sh
```

Open [the desk](http://127.0.0.1:8430). Load Shenzhen. Compare lines 5 and 9, preview USD, then restore the original. Duty returns to blank. Remove the verification reference and rerun to see the supplier comparison disappear.

## Evidence and limits

The six examples are synthetic. The [paired regression report](materials/evidence/Benchmark.md) compares text and searchable PDF results with earlier versions. The separate research inputs and answer file are outside this source distribution. No production accuracy or time savings have been established. Use anonymised test files. Confirm rules, current lists and eligibility with qualified reviewers before any operational use.

See the [technical guide](code/README.md) for browser checks, model limits, reference data and receipt verification. Localisation test strings use Unicode escapes in the Python source. The [third-party notices](code/THIRD_PARTY_NOTICES.txt) describe bundled components. This source snapshot grants no additional licence to third-party data.

To check the unmodified extraction before building, run `shasum -a 256 -c SHA256SUMS` from this directory.
