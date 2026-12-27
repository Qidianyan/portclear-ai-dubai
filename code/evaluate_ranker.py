"""Authored regression set. Accessory exclusions informed by first run. Family retrieval only."""

import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / "backend"))
from catalog import PRODUCTS, classify, tokens

# Reference family labels reflect the limited catalogue, not independent tariff rulings.
examples = {
    "72091790": [
        "uncoated cold reduced steel in coil 0.7 x 1250 mm",
        "cold rolled low carbon steel coils for stamping",
        "\u975e\u5408\u91d1\u94a2\u51b7\u8f67\u5377\u6750",
    ],
    "72193310": [
        "cold rolled stainless steel sheet grade 316L",
        "2 mm stainless strip 304L",
        "\u4e0d\u9508\u94a2\u8584\u677f \u51b7\u8f67",
    ],
    "76042100": [
        "hollow aluminum extrusions for curtain walls",
        "6063 T6 hollow profiles aluminium alloy",
        "\u5efa\u7b51\u7528\u94dd\u5408\u91d1\u7a7a\u5fc3\u578b\u6750",
    ],
    "76042990": [
        "solid aluminum alloy window profiles",
        "6061 T6 solid aluminium extrusion",
        "\u5b9e\u5fc3\u94dd\u5408\u91d1\u578b\u6750",
    ],
    "841370": [
        "centrifugal process pump horizontal",
        "single stage centrifugal pumps for irrigation",
        "\u5de5\u4e1a\u7528\u79bb\u5fc3\u6c34\u6cf5",
    ],
    "850152": [
        "three phase motor 15 kW",
        "multiphase industrial motor 7.5 kW",
        "\u4e09\u76f8\u4ea4\u6d41\u5f02\u6b65\u7535\u673a",
    ],
    "850440": [
        "grid connected inverter PV 60 kVA",
        "industrial static converter AC to DC",
        "\u5e76\u7f51\u5149\u4f0f\u9006\u53d8\u5668",
    ],
    "85076000": [
        "lithium ion industrial battery pack",
        "Li ion storage batteries",
        "\u5145\u7535\u9502\u79bb\u5b50\u7535\u6c60\u7ec4",
    ],
    "85414300": [
        "monocrystalline solar modules 600W",
        "photovoltaic solar cell panels",
        "\u5355\u6676\u7845\u5149\u4f0f\u7ec4\u4ef6",
    ],
    None: [
        "steel chairs",
        "car battery charger",
        "pump bearing assembly",
        "plastic window profiles",
        "reclaimed copper wire",
        "cold rolled aluminium coil",
        "wooden door frames",
        "stainless fasteners",
        "inverter mounting bracket",
        "electric motor spare parts",
        "centrifugal pump motor",
        "nickel metal hydride battery",
        "solar panel cleaning brush",
        "aluminum alloy billet",
        "brass hollow profiles",
        "solar panel clamps",
        "rolled copper sheet",
        "packaging for lithium ion batteries",
    ],
}
training = [(key, v) for key, values in PRODUCTS.items() for v in values.split("|")]


def baseline(text):
    observed = tokens(text)
    scores = [
        (len(observed & tokens(v)) / len(observed | tokens(v)), k) for k, v in training
    ]
    score, k = max(scores)
    return k if score >= 0.5 else None


def metrics(rows, method):
    inside = [r for r in rows if r["expected"]]
    other = [r for r in rows if not r["expected"]]
    return {
        "inside": len(inside),
        "correct": sum(r[method] == r["expected"] for r in inside),
        "abstained": sum(r[method] is None for r in inside),
        "misrouted": sum(
            bool(r[method] and r[method] != r["expected"]) for r in inside
        ),
        "outside": len(other),
        "false_suggestions": sum(r[method] is not None for r in other),
    }


rows = []
for expected, labels in examples.items():
    for text in labels:
        assert text.casefold() not in {v.casefold() for _, v in training}
        ranking = classify(text, None)
        assert ranking["cn8"] is None and ranking["hs6"] is None
        rows.append(
            {
                "text": text,
                "expected": expected,
                "ranker": ranking["suggested"],
                "score": ranking["rank_score"],
                "jaccard": baseline(text),
            }
        )
summary = {m: metrics(rows, m) for m in ("ranker", "jaccard")}
print(summary)
print([r["text"] for r in rows if r["expected"] != r["ranker"]])
(root.parent / "materials/evidence/ranking.json").write_text(
    json.dumps(
        {
            "method": "Development set. The first run informed accessory exclusions. Nine families, exact training strings excluded. Jaccard nearest phrase at 0.5 with lexicographic tie-break. No prevalence, generalisation or legal accuracy inference.",
            "summary": summary,
            "rows": rows,
        },
        ensure_ascii=False,
        indent=2,
    )
)
