"""Build a bounded evidence graph. Pricing and receipt creation happen in the browser."""

import json
import sys
from decimal import Decimal
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[1] / "backend"))
from cases import CASES
from engine import RULE_HASH, SOURCES, proposal, run

# A simulated document amendment, never an inferred correction.
choices = {
    "CNSHA": [
        ("Match coil count", 10, "7 coils", "8 coils"),
        ("Match net mass", 10, "159.8 MT", "160 MT"),
        ("Match terms", 11, "CIF", "FOB"),
    ],
    "CNSZX": [
        ("Preview USD correction", 9, "Currency EUR", "Currency USD"),
        ("Remove verification", 13, " | Verification ref: V-26-841", ""),
    ],
    "CNNGB": [
        ("Align origin", 8, "Origin UAE", "Origin CN"),
        ("Align gross mass", 8, "7,200", "7,020"),
    ],
    "INBOM": [("Correct gross mass", 8, "59800", "61000")],
    "OMSOH": [("Match heat number", 10, "OM-035", "OM-053")],
    "EGALY": [
        ("Use 2026 report", 13, "Period: 2025", "Period: 2026"),
        ("Supply reference", 14, "pending", "EG-26-02"),
    ],
}


def scenario(raw, port, mask):
    lines = raw.split("\n")
    for i, (_, line, old, new) in enumerate(choices[port]):
        if mask & (1 << i):
            assert lines[line - 1].count(old) == 1
            lines[line - 1] = lines[line - 1].replace(old, new)
    return "\n".join(lines)


def reference(raw, port, mask, price="75.36", prior="0"):
    def compute(text, rev=None):
        return {
            r["stage"]: r["data"]
            for r in run(text, Decimal(price), Decimal(prior), rev)
        }

    rev = None
    text = scenario(raw, port, mask)
    if port == "CNSZX" and mask & 1:
        parent = scenario(raw, port, mask - 1)
        source = compute(parent)
        patch, updated = proposal(parent, source["documents"])
        assert updated == text
        rev = dict(
            **patch,
            parent_sha256=source["dossier"]["receipt_sha256"],
            original_sha256=source["documents"]["sha256"],
            previous_decision=source["policy"]["status"],
            authority="Operator-requested scenario only. Obtain signed issuer correction.",
        )
    return compute(text, rev)


def build():
    bundles = []
    for city, title, port, raw in CASES:
        variants = []
        for mask in range(1 << len(choices[port])):
            obj = reference(raw, port, mask)
            d, h, c, g, _r = obj.values()
            for k in (
                "mainland",
                "general_5pct",
                "supervised_reexport",
                "temporary_deposit_scenario",
                "conditional_difference",
            ):
                del h[k]
            if c.get("default"):
                for k in (
                    "cost",
                    "supplier_cost",
                    "markup_effect",
                    "evidence_delta",
                    "threshold_exceeded",
                    "status",
                    "eur_per_t",
                    "prior_t",
                    "ytd_t",
                ):
                    del c[k]
                for line in (c["default"], c["supplier"]):
                    if line:
                        del line["cost"]
            variants.append([d, h, c, g])
        bundles.append(
            {
                "city": city,
                "title": title,
                "port": port,
                "text": raw,
                "options": choices[port],
                "variants": variants,
            }
        )
    return {"bundles": bundles, "rules": RULE_HASH, "sources": SOURCES}


if __name__ == "__main__":
    assert __debug__
    (here / "evidence.json").write_text(
        json.dumps(build(), default=str, separators=(",", ":"))
    )
