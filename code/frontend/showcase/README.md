# Browser Interactive Showcase

This independent Vite entry exercises six synthetic one-line shipments. No API, model download, analytics or remote asset is used by the page. Its relative asset URLs work below a project path. Serve the contents of the built directory over HTTPS or loopback HTTP so Web Crypto can issue the receipts. Opening the HTML as a local file is unsupported.

## Build and verify

From the repository root, activate the Python environment described in the technical guide. Use the pinned frontend dependencies.

```sh
cd code/frontend
npm ci
sh showcase/build.sh
python3 -m pip install playwright==1.65.0
python3 -m playwright install chromium webkit
python3 showcase/check.py showcase/dist /tmp/portclear-browser
TEST_BROWSER=webkit python3 showcase/check.py showcase/dist /tmp/portclear-browser
```

For an approved Pages deployment, the publication root is the **contents of showcase/dist**, including index.html and .nojekyll. The full-stack client uses the separate frontend/dist directory. No automatic deployment is configured.

## What the browser does

Start with Shenzhen. Download the original JSON, preview USD, download the revised JSON and restore the original. Remove the verification reference and inspect line 13. The supplier estimate disappears while the default remains. In Sohar, reconcile the heat number before adding one gram of prior imports.

The build compiles document parsing, classification, policy and factor selection from the Python engine for 24 evidence combinations. It omits the final prices and receipts. The browser reconstructs each input, computes duty, threshold and carbon charges with scaled integer arithmetic, and hashes a new PortClear 1.1 receipt. Use the same price and verification setting for both sides of a currency revision. Other hypothetical changes create standalone records. The original six files stay unchanged.

The browser test visits the project subpath, disconnects the browser after the three initial assets load, verifies layouts and source links, downloads 78 actual JSON files and checks them against the Python engine and receipt verifier. One run covers all three prices and both prior settings in Sohar.

The showcase accepts no customer uploads. Use the local FastAPI application for new text or searchable PDFs. Scanned images require an external OCR step and human checking. All estimates are conditional working papers.
