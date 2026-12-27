# PortClear AI | What one bad field changes

**100 synthetic text bundles, each paired with a clean control.** Each pair differs on one line. All 100 dirty files identified the affected field and linked the changed line. All 100 controls retained both customs and carbon calculations. These are regression results from the development team. The proposed 100-file customer pilot still requires permission and independent review.

| Fault type | Files | Withhold | Keep visible |
|---|---:|---|---|
| Identity, quantity, package, code, duplicate total or route | 50 | Duty and both carbon scenarios | Evidence and reason |
| Currency, terms or declared CIF | 20 | Duty | Both carbon scenarios |
| Net mass, gross mass or uncertain ton unit | 15 | Both carbon scenarios | Duty |
| Operator year, verification reference or SEFA | 15 | Supplier estimate | Duty and default estimate |

85 files required a Hold. The last 15 required supplier evidence under Review. The engine returned 30 duty, 35 default and 20 supplier amounts on dirty files, including applicable zeros at or below the threshold. All 85 matched the independent calculations in currency and amount. The other 215 entries were withheld. All 300 corresponding control amounts matched. No conversion to a common currency was applied.

**Comparison.** The earlier packaged engine passed 92 of 100 dirty cases under the same field and amount checks. Three conflicting CIF values lacked a specific field flag. Five invoice currency labels triggered an unnecessary carbon stop. A separate line check found only 82 of 100 changed lines attached to the relevant issue, including omissions for duplicate totals and ambiguous tons. The updated build passed all 100 on both measures. The same corpus informed the fixes. This is a paired engineering test, with no field accuracy inference.

**Searchable PDF replay.** We printed each text bundle and its control in Chromium, then fed the same PDF bytes to both versions. A match requires the expected amounts or blanks across eight outputs, the relevant issue for dirty files, the applicable duty currency and the same decision as text. A manual referral counts as a miss. Separately we compared the ordered source, field and value triples with the text run.

| Matched out of 100 | Earlier build | R5 |
|---|---:|---:|
| Dirty PDFs | 60 | 100 |
| Control PDFs | 59 | 100 |
| Dirty PDFs with identical evidence triples | 59 | 100 |
| Control PDFs with identical evidence triples | 59 | 100 |

Each group included 20 Arabic and 20 Arabic-English label sets. All 40 previously required manual review. Horizontal text positions and marked direction runs now preserve the logical fields and the order of digits. A Chinese mass boundary also needed repair. The product names in this test are English. Four additional printed variants tested an unfamiliar amount, currency disagreement, weight disagreement and a repeated invoice. Twelve uncertain or damaged variants returned HTTP 422, including a raster-only page, missing font, conflicting digit mapping and rotations. Another test printed four versions of an Arabic form with left-to-right, right-to-left and automatic page direction. The final 12 results matched the corresponding labelled text, including issuer currency and weight conflicts. This checks a marked title and a label at the right edge of each Arabic line. No OCR is built in. Other PDF producers, arbitrary tables and customer paperwork remain unvalidated.

**Browser comparison.** In each of Chromium and WebKit the sandbox matched FastAPI on 205 runs, including both text groups and five custom scenarios. We compared duty, default, supplier and difference values, status and the receipt digest. The implementations share Python rules. This measures consistency and does not provide independent evidence of legal correctness. The sandbox can encrypt both records and replay their source. Neither encryption nor replay authenticates an issuer.

**Reproduction boundary.** A separate generator read the pinned [Commission workbooks](https://taxation-customs.ec.europa.eu/carbon-border-adjustment-mechanism/cbam-legislation-and-guidance_en) and [UAE base schedule](https://www.trade.gov.ae/documents/d/guest/uae-eurasia_epa) directly. Fraction arithmetic checks cent rounding and threshold activation across four CN codes, eight origins, eight currencies and Q1–Q3 2026 reference prices. It tests the same policy assumptions as the desk. It cannot establish legal applicability. All 200 input and result receipts verified and repeated. Changing the recorded duty, carbon amount or input fingerprint failed verification in 600 separate checks. Receipts are unsigned.

**Port costs.** The [November 2023 DP World book](https://www.dpworld.com/uae/-/media/project/dpwg/dpwg-tenant/mea/uae/media-files/publications/newmediafiles/dpw-tariffs-jea_mr_november-2023-edition.pdf#page=38), item 511.1(a), provides historical dry import storage scenarios. For example, two standard 40 ft boxes held 16 days give AED 2,252 using five days at 164 and one at 306 per box. This assumes no special free period. A standalone worksheet supplies the figure. Removing the worksheet from each control changed its receipt while preserving customs and carbon results. The agent does not quote port fees.

Input set SHA-256 `f5680b0ed4020e6e2928561b7c200717b8ae10fa7c7af4f3f5547f8b9a71d848`

Expected results SHA-256 `70139b77db246ad943795c1324974e24709383f84ab99d96d7c89deacf652d6a`

The research corpus and its answer file stay outside the application and both distribution archives. The product has six built-in examples.
