"""Offline consistency check. Optional parent ties a preview to the supplied original."""

import json
import sys
from decimal import ROUND_HALF_UP, localcontext
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path


def digest(obj):
    return sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def require(match, reason):
    if not match:
        raise ValueError(reason)


def verify(obj, parent=None):
    docs, tax, carb, guard, dossier = (
        obj[k] for k in ("documents", "tariff", "carbon", "policy", "dossier")
    )
    ledger = dossier["receipt"]
    code = digest(ledger)
    require(
        dossier["receipt_sha256"] == code and code[:12] == dossier["reference"],
        "receipt",
    )
    require(digest([docs, tax, carb, guard]) == ledger["results_sha256"], "stage data")
    require(
        docs["sha256"] == ledger["input_sha256"]
        and guard["un_hash"] == ledger["un_sha256"],
        "source",
    )
    require(
        sha256((Path(__file__).parent / "backend/rules.json").read_bytes()).hexdigest()
        == ledger["rules_sha256"],
        "rules",
    )
    require(
        guard["status"] == dossier["decision"]
        and dossier["tasks"] == [i["action"] for i in guard["actions"]],
        "decision or tasks",
    )
    require(
        guard["score"] == min(100, sum(i["points"] for i in guard["actions"])),
        "priority",
    )
    revision = ledger["revision"]
    if revision:
        require(
            parent is not None and not parent["dossier"]["receipt"]["revision"],
            "provide original JSON",
        )
        require(
            verify(parent) == revision["parent_sha256"]
            and parent["documents"]["sha256"] == revision["original_sha256"],
            "parent",
        )
        require(
            parent["dossier"]["receipt"]["settings"] == ledger["settings"],
            "changed settings",
        )
        require(
            all(revision[k] == v for k, v in parent["documents"]["proposal"].items()),
            "change",
        )
        expected = [dict(r) for r in parent["documents"]["evidence"]]
        for row in expected:
            if all(row[k] == revision[k] for k in ("field", "source", "line")):
                require(row["value"] == revision["before"], "original currency")
                row["value"] = revision["after"]
        require(expected == docs["evidence"], "unexpected change")
    if tax["blocked_by"]:
        require(tax["mainland"] is None, "blocked duty")

    def cents(x):
        return x.quantize(D(".01"), rounding=ROUND_HALF_UP)

    with localcontext() as ctx:
        ctx.prec = 60
        if tax["mainland"] is not None:
            require(
                D(tax["mainland"]) == cents(D(tax["cif"]) * D(tax["standard_rate"])),
                "duty",
            )
        if "default" in carb:
            tonnes = D(docs["values"]["net_kg"]) / 1000
            active = tonnes + D(ledger["settings"]["prior_t"]) > 50
            price = D(ledger["settings"]["price_eur"])
            require(active == carb["threshold_exceeded"], "threshold")
            for key in ["default", "supplier"]:
                entry = carb[key]
                if entry is None:
                    continue
                emissions = tonnes * D(entry["intensity"])
                if key == "default":
                    require(
                        emissions == tonnes * D(carb["source"]["base"]) * D("1.1"),
                        "default emissions",
                    )
                    require(
                        D(entry["sefa"]) == D(carb["source"]["benchmark"]) * D(".975"),
                        "allocation",
                    )
                qty = max(D(0), emissions - tonnes * D(entry["sefa"]))
                require(
                    qty == D(entry["certificates"])
                    and cents(qty * price) == D(entry["cost"]),
                    "certificate reconciliation",
                )
                require(
                    D(carb["cost" if key == "default" else "supplier_cost"])
                    == (cents(qty * price) if active else D(0)),
                    "exposure",
                )
    return code


if __name__ == "__main__":
    print(verify(*(json.loads(Path(path).read_text()) for path in sys.argv[1:])))
