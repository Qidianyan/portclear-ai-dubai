"""Local browser adapter. The worker passes text as data only."""

import json
import re
from decimal import Decimal

from engine import proposal, run
from verify_receipt import verify


def compute(text, price, prior, confirm=None):
    if (
        not 4 <= len(text) <= 60000
        or not text.strip()
        or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff\ud800-\udfff]", text)
    ):
        raise ValueError("Use one labelled text shipment of 4 to 60,000 characters.")
    if not re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,4})?", price) or not re.fullmatch(
        r"[0-9]{1,10}(?:\.[0-9]{1,6})?", prior
    ):
        raise ValueError("Check decimal places for the price and prior tonnes.")
    price, prior = Decimal(price), Decimal(prior)
    if not 0 < price <= 10000 or not 0 <= prior <= 1000000000:
        raise ValueError("Price or prior mass outside range.")

    def calc(raw, revision=None):
        return json.loads(
            json.dumps(
                {i["stage"]: i["data"] for i in run(raw, price, prior, revision)},
                default=str,
            )
        )

    original = calc(text)
    current = original
    if confirm:
        change = proposal(text, original["documents"])
        if not change or verify(original) != confirm:
            raise ValueError("Review the original again.")
        patch, updated = change
        current = calc(
            updated,
            dict(
                **patch,
                parent_sha256=confirm,
                original_sha256=original["documents"]["sha256"],
                previous_decision=original["policy"]["status"],
                authority="Operator-requested scenario only. Obtain signed issuer correction.",
            ),
        )
        if any(x["field"] == "currency" for x in current["documents"]["issues"]):
            raise ValueError("Manual currency review required.")
        current["parent"] = original
    current["source_text"] = text
    verify(current, current.get("parent"))
    return current


def dispatch(message):
    args = json.loads(message)
    if "check" in args:
        obj = args["check"]
        code = verify(obj, obj.get("parent"))
        record = obj["dossier"]["receipt"]
        expected = compute(
            obj["source_text"],
            record["settings"]["price_eur"],
            record["settings"]["prior_t"],
            (record["revision"] or {}).get("parent_sha256"),
        )
        if expected != obj:
            for item in (expected, obj):
                item["dossier"].pop("created", None)
                if "parent" in item:
                    item["parent"]["dossier"].pop("created", None)
            if expected != obj:
                raise ValueError("Replay mismatch")
        return json.dumps({"verified": code})
    return json.dumps(compute(**args))
