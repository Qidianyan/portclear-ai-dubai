# Browser Interactive Showcase

This independent Vite entry exercises six synthetic one-line shipments. The sandbox fetches its own WebAssembly interpreter, standard library, model weights and Python modules from the same static directory. No trade data is uploaded. Its relative asset URLs work below a project path. Serve the contents of the built directory over HTTPS or loopback HTTP so Web Crypto can issue the receipts. Opening the HTML as a local file is unsupported.

## Build and verify

From the repository root, activate the Python environment described in the technical guide. Use Node 24 and the pinned frontend dependencies. The build fetches the hash-checked Pyodide 0.29.3 npm tarball. Set PYODIDE_TGZ to an existing copy to reuse it. Runtime notices include the virtual filesystem path adjustment.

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

## Try your documents

Wait for Local engine ready. Start with a template or paste one anonymised, labelled invoice and packing list with an optional operator report. Edit the HS declaration, currency, net mass or verification reference in place. The running tab can now work offline. A cold reload requires the static files again. This browser edition takes text only. Searchable PDF import belongs to the local FastAPI application and scans need external OCR.

The Web Worker executes the shared Python parser, rule tables and decimal calculations. It uses the trained ranking weights with scalar arithmetic in place of native NumPy. Results clear on edits. A supported packing currency preview binds the source and original receipt. Free edits begin new analyses.

Export sandbox JSON for readable evidence or select encrypted export for both records. Keep the passphrase separately. The envelope uses AES-256-GCM and a fresh salt and IV with PBKDF2-SHA256 at 600,000 iterations. Reopen the sandbox export in the checker to verify the chain and replay its source under this build. Creation time is ignored. The check cannot establish who issued the documents. No password recovery is available. Case desk JSON is a separate format checked by the Python verifier.

## D33 ROI and test scope

At 60 files, 20 minutes each and USD 45 per hour, the capacity value is USD 900. A USD 600 desk fee leaves USD 300. Change the extra review time to see the break-even volume move. The importer panel follows the current sandbox receipt. Remove the verification reference and the conditional difference disappears. No tax outcome contributes to staff capacity.

The Playwright checks disconnect after the runtime loads, exercise eight widths, download 78 case records, test both sandbox formats and reject changes to the parent and source. Separate research comparisons used a frozen synthetic corpus outside the source package. Any estimate needs a human review.
