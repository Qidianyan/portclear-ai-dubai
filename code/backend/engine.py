"""2026 desk rules for a single commodity line. All financial math is decimal."""

import json
import re
import time
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, localcontext
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path

from catalog import classify
from documents import parse
from watch import digest

UN = json.loads(Path(__file__).with_name("un.json").read_text())
EU = "https://taxation-customs.ec.europa.eu/carbon-border-adjustment-mechanism/"
DC = "https://www.dubaicustoms.gov.ae/en/"
SOURCES = {
    "UAE base": "https://www.trade.gov.ae/documents/d/guest/uae-eurasia_epa",
    "Tariff": DC + "CustomsInformation/Pages/IntegratedCustomsTariff.aspx",
    "CIF": DC + "mobile/Pages/faq.aspx",
    "JAFZA": "https://www.jafza.ae/resource-centre/downloads/jafza-rules-regulations/",
    "Zone": "https://assets.u.ae/api/public/content/93364cf3bf2f44be9f2d154285f16d8c?v=07252fa6",
    "Tables": EU + "cbam-legislation-and-guidance_en",
    "ETS": EU + "price-cbam-certificates_en",
    "Scope": "https://eur-lex.europa.eu/eli/reg/2025/2083/oj/eng",
    "Defaults": "https://eur-lex.europa.eu/eli/reg_impl/2026/1740/oj/eng",
    "SEFA": "https://eur-lex.europa.eu/eli/reg_impl/2025/2620/oj/eng",
    "CSCF": "https://eur-lex.europa.eu/eli/dec_impl/2026/1862/oj/eng",
    "UN": "https://main.un.org/securitycouncil/en/content/un-sc-consolidated-list",
    "EOCN": "https://www.uaeiec.gov.ae/API/Upload/DownloadFile?FileID=1852fefa-f0a7-4629-9515-78c13fd7354e",
}
RULE_BYTES = Path(__file__).with_name("rules.json").read_bytes()
RULES = json.loads(RULE_BYTES)
RULE_HASH = sha256(RULE_BYTES).hexdigest()
SOURCES.update({k: v["url"] for k, v in RULES["publications"].items()})
COMMON = {
    "scope",
    "goods",
    "hs",
    "shipment",
    "origin",
    "destination",
    "qty",
    "package",
    "heat",
    "lot",
    "grade",
}
VALUATION = COMMON | {"amount", "terms", "currency", "freight", "insurance", "cif"}
MASS = COMMON | {"mass", "net_kg", "gross_kg"}
REPORT = {"installation", "period", "direct", "sefa", "indirect", "verification"}


def money(x):
    return x.quantize(D(".01"), rounding=ROUND_HALF_UP)


def duty(doc):
    v = {r["field"]: r["value"] for r in doc["evidence"] if r["source"] == "invoice"}
    h = classify(v.get("goods", ""), v.get("hs"))
    blocked = {i["field"] for i in doc["issues"]} & VALUATION
    if not h["hs6"] or not h["suggested"] or h["disagreement"]:
        blocked.add("classification")
    if not all(
        v.get(k)
        for k in ("terms", "amount", "currency", "origin", "destination", "qty")
    ):
        blocked.add("invoice")
    terms = v.get("terms")
    explicit = v.get("cif")
    cif = None
    if terms == "CIF":
        cif = v.get("amount")
    elif terms == "FOB" and all(k in v for k in ("amount", "freight", "insurance")):
        cif = v["amount"] + v["freight"] + v["insurance"]
    elif terms == "DDP":
        cif = explicit
    if explicit and explicit != cif:
        blocked.add("CIF mismatch")
    if not cif:
        blocked.add("CIF inputs")
    if blocked:
        cif = None
    ref = RULES["tariff"].get(h["hs6"])
    if v.get("origin") == "AE":
        ref = None
        blocked.add("UAE domestic origin")
    if h["hs6"] == "850440":
        # Multiple local extensions. Never infer a residual line from HS6.
        ref = None
        blocked.add("UAE extension")
    rate = D(ref["percent"]) / 100 if ref and not blocked else None
    mainland = money(cif * rate) if cif and rate is not None else None
    if h["hs6"]:
        h["hierarchy"] = {
            "chapter": h["hs6"][:2],
            "heading": h["hs6"][:4],
            "subheading": h["hs6"],
        }
    return dict(
        **h,
        blocked_by=sorted(blocked),
        currency=v.get("currency") if "currency" not in blocked else None,
        cif=cif,
        mainland=mainland,
        standard_rate=rate,
        uae_base_line=ref["line"] if ref else None,
        schedule_page=ref["page"] if ref else None,
        general_5pct=money(cif * D(".05")) if cif else None,
        supervised_reexport=0
        if mainland is not None and v["destination"] == "NL"
        else None,
        temporary_deposit_scenario=mainland,
        conditional_difference=mainland if v.get("destination") == "NL" else None,
        basis="2026 scenario. UAE Annex 2B base column only. Check GCC12, origin, exemptions and remedies. No preferences, VAT or destination duties. JAFZA assumes controlled exit. Deposits require eligible temporary admission and timely discharge.",
    )


def carbon(doc, h, price, prior):
    v = doc["values"]
    cn = h["cn8"]
    orig = v.get("origin")
    issues = {i["field"] for i in doc["issues"]}
    if v.get("destination") == "AE" and not issues & {
        "destination",
        "scope",
        "shipment",
    }:
        return {"status": "UAE destination", "cost": None}
    if v.get("destination") != "NL":
        return {"status": "Route unresolved", "cost": None}
    if (
        issues & MASS
        or "classification" in h["blocked_by"]
        or "invoice" in h["blocked_by"]
    ):
        return {
            "status": "Shipment evidence unresolved",
            "blocked_by": sorted(
                issues & MASS | ({"classification", "invoice"} & set(h["blocked_by"]))
            ),
            "cost": None,
        }
    if h["hs6"].startswith(("84", "85")):
        return {"status": "Outside metal scope", "cost": None}
    factor = RULES["factors"].get(cn, {}).get(orig)
    if not factor or not any(
        r["field"] == "net_kg" and r["source"] == "invoice" for r in doc["evidence"]
    ):
        return {"status": "CN8, factor or mass unresolved", "cost": None}
    mass = v["net_kg"] / 1000
    base = D(factor["base"])
    benchmark = D(factor["benchmark"])
    sefa = benchmark * D(".975")

    def estimate(factor, allocation, indirect=None):
        certificates = max(D(0), mass * (factor - allocation))
        return {
            "intensity": factor,
            "direct": mass * factor,
            "indirect": indirect * mass if indirect is not None else None,
            "footprint": mass * (factor + indirect) if indirect is not None else None,
            "sefa": allocation,
            "certificates": certificates,
            "cost": money(certificates * price),
        }

    default = estimate(base * D("1.10"), sefa)
    operator = {
        r["field"]: r["value"] for r in doc["evidence"] if r["source"] == "operator"
    }
    actual = None
    if (
        operator.get("period") == "2026"
        and all(
            re.fullmatch(r"(?=.*[A-Za-z0-9])[\w./-]{3,80}", operator.get(k, ""))
            and operator[k].lower()
            not in (
                "pending",
                "unknown",
                "missing",
                "none",
                "n/a",
                "null",
                "absent",
                "tbd",
                "not-verified",
            )
            for k in ("verification", "installation")
        )
        and "direct" in operator
        and "sefa" in operator
        and not issues & REPORT
    ):
        actual = estimate(
            operator["direct"], operator["sefa"], operator.get("indirect")
        )
    active = mass + prior > 50
    return {
        "status": "Threshold exceeded" if active else "At or below 50 t YTD",
        "tonnes": mass,
        "prior_t": prior,
        "eur_per_t": price,
        "base": base,
        "markup": "10%",
        "benchmark": benchmark,
        "route": factor["route"],
        "source": factor,
        "ytd_t": mass + prior,
        "threshold_exceeded": active,
        "supplier_cost": (actual["cost"] if active else D(0)) if actual else None,
        "source_rows": f"{orig} {factor['row']} / BM B {factor['bm_row']}",
        "default": default,
        "supplier": actual,
        "markup_effect": default["cost"] - estimate(base, sefa)["cost"],
        "evidence_delta": default["cost"] - actual["cost"] if actual else None,
        "cost": default["cost"] if active else D(0),
        "assumption": "2026. Importer annual threshold across four sectors. Full year exposed if crossed. Direct only. CSCF 1, CBAM factor 0.975. No origin carbon credit. Supplier SEFA supplied inclusive of precursors. Comparison conditional on accredited verification, even below threshold. Continuous certificate estimate before annual reconciliation.",
    }


def guard(doc, h, c, raw):
    flags = [dict(item) for item in doc["issues"]]

    def flag(k, msg, action, n):
        flags.append({"field": k, "detail": msg, "action": action, "points": n})

    if h["disagreement"] or not h["hs6"] or not h["declared"] or not h["suggested"]:
        flag(
            "classification",
            "Unconfirmed product code",
            "Obtain technical specifications and a broker classification.",
            20,
        )
    if "CIF mismatch" in h["blocked_by"]:
        flag(
            "cif",
            "Declared CIF does not reconcile with invoice terms and costs",
            "Request a signed value breakdown from the issuer.",
            0,
        )
    if h["blocked_by"]:
        flag(
            "valuation",
            "Duty withheld · " + ", ".join(h["blocked_by"]),
            "Resolve invoice evidence and verify the UAE line with a broker.",
            16,
        )
    if (
        h["hs6"]
        and h["hs6"][:2] in ("72", "76")
        and not {"heat", "grade"}
        <= {r["field"] for r in doc["evidence"] if r["source"] == "mtc"}
    ):
        flag(
            "MTC",
            "Missing material certificate",
            "Request mill certificate with grade, heat and lot.",
            14,
        )
    if "default" in c and not c.get("supplier"):
        flag(
            "operator",
            "Default method",
            "Request installation report including verified precursors and SEFA.",
            12,
        )
    if c.get("supplier"):
        flag(
            "verification",
            "Supplier scenario only",
            "Validate auditor accreditation, report scope, period and precursor calculation.",
            8,
        )
    if "unresolved" in c["status"]:
        flag(
            "CBAM",
            c["status"],
            "Resolve route, factor and net tonnes with importer.",
            18,
        )
    if re.search(r"gcc origin|repack", raw, re.IGNORECASE):
        flag(
            "preference",
            "Repacking cannot establish GCC origin",
            "Remove unsupported preference and obtain an origin ruling.",
            28,
        )
    hits = []
    for r in doc["evidence"]:
        if r["field"] in ("buyer", "seller"):
            for ref in UN["index"].get(digest(r["value"]), []):
                hits.append({"line": r["line"], "ref": ref})
    if hits:
        flag(
            "sanctions",
            "UN name match",
            "Stop movement. Escalate identifiers and ownership to compliance.",
            100,
        )
    if re.search(
        r"military|missile|nuclear|weapon|defence|centrifuge", raw, re.IGNORECASE
    ):
        flag(
            "end use",
            "Sensitive end use",
            "Suspend dispatch for end-user due diligence and export licence review.",
            75,
        )
    if h["hs6"] in ("850440", "850152", "841370"):
        flag(
            "dual use",
            "Technical review",
            "Compare performance specifications and end use with the UAE control list.",
            15,
        )
    if "operator" in doc["documents"] and "default" in c and not c.get("supplier"):
        flag(
            "report",
            "Operator evidence incomplete or inconsistent",
            "Confirm installation, 2026 period, direct intensity, SEFA and verification ID.",
            12,
        )
    groups = {
        "cif": {"cif", "amount", "freight", "insurance", "terms"},
        "classification": {"hs", "goods"},
        "sanctions": {"buyer", "seller"},
        "mass": {"net_kg", "gross_kg"},
        "verification": REPORT,
        "report": REPORT,
        "end use": {"end_use"},
        "valuation": VALUATION & set(h["blocked_by"]),
    }
    index = {}
    for item in doc["evidence"]:
        index.setdefault(item["field"], set()).add(item["line"])
    for flag_item in flags:
        key = flag_item["field"]
        fields = groups.get(key, {key})
        flag_item["lines"] = sorted(
            set(flag_item.get("lines", [])).union(
                *(index.get(k, set()) for k in fields)
            )
        )[:12]
    flags.sort(key=lambda f: -f["points"])
    score = min(100, sum(i["points"] for i in flags))
    return {
        "score": score,
        "status": "Hold"
        if score >= 40 or hits or h["blocked_by"] or "unresolved" in c["status"]
        else "Review",
        "actions": flags,
        "un_matches": hits,
        "un_as_of": UN["as_of"],
        "un_records": UN["entries"],
        "un_hash": UN["source_sha256"],
        "policy": "Triage points capped at 100. Hold from 40 or on unresolved duty or CBAM inputs. Exact normalized names only. Refresh UN, UAE and EU lists and check ownership, end use and permits before release.",
    }


def fingerprint(data):
    return sha256(
        json.dumps(data, sort_keys=True, default=str, separators=(",", ":")).encode()
    ).hexdigest()


def proposal(raw, doc):
    rows = [r for r in doc["evidence"] if r["field"] == "currency"]
    inv = {r["value"] for r in rows if r["source"] == "invoice"}
    other = [r for r in rows if r["source"] == "packing"]
    if (
        len(inv) != 1
        or len(other) != 1
        or any(i["field"] in ("scope", "shipment") for i in doc["issues"])
    ):
        return None
    before = other[0]["value"]
    after = next(iter(inv))
    n = other[0]["line"]
    if before == after:
        return None
    lines = raw.splitlines(keepends=True)
    updated, count = re.subn(
        r"(?i)(^|[|;\t])(\s*currency\s*[:=]?\s*)" + before + r"(?=\s*(?:[|;\t]|$))",
        lambda m: m[1] + m[2] + after,
        lines[n - 1],
    )
    if count != 1:
        return None
    lines[n - 1] = updated
    return {
        "field": "currency",
        "source": "packing",
        "line": n,
        "before": before,
        "after": after,
    }, "".join(lines)


def dossier(d, h, c, g, price, prior, revision):
    settings = {"price_eur": str(price), "prior_t": str(prior), "year": 2026}
    ledger = {
        "input_sha256": d["sha256"],
        "settings": settings,
        "revision": revision,
        "rules_sha256": RULE_HASH,
        "un_sha256": UN["source_sha256"],
        "version": "1.1",
        "results_sha256": fingerprint([d, h, c, g]),
    }
    digest = fingerprint(ledger)
    return {
        "schema": "PortClear/1.1",
        "receipt": ledger,
        "receipt_sha256": digest,
        "created": datetime.now(UTC).isoformat(),
        "decision": g["status"],
        "reference": digest[:12],
        "scope": "Single-line 2026 working papers. No authority filing or clearance.",
        "broker": f"{g['status']} · Verify origin and GCC12 for HS {h['hs6'] or 'unresolved'}."
        + (
            " Document supervised entry and exit."
            if d["values"].get("destination") == "NL"
            else ""
        ),
        "importer": "Confirm UAE import requirements."
        if c["status"] == "UAE destination"
        else f"{c['status']} · Confirm importer-wide annual tonnage, authorisation, emissions method and carbon price paid.",
        "tasks": [i["action"] for i in g["actions"]],
        "sources": SOURCES,
    }


def run(raw, price=D("75.36"), prior=D(0), revision=None):
    out = {}
    for name, fn, sources in [
        ("documents", lambda: parse(raw), ["Input lines"]),
        (
            "tariff",
            lambda: duty(out["documents"]),
            ["Tariff", "UAE base", "CIF", "JAFZA", "Zone"],
        ),
        (
            "carbon",
            lambda: carbon(out["documents"], out["tariff"], price, prior),
            [
                "Tables",
                "defaults",
                "benchmarks",
                "Defaults",
                "SEFA",
                "CSCF",
                "Scope",
                "ETS",
            ],
        ),
        ("policy", lambda: guard(*out.values(), raw), ["UN", "EOCN"]),
        (
            "dossier",
            lambda: dossier(*out.values(), price, prior, revision),
            ["Input SHA-256", "Stages 1–4"],
        ),
    ]:
        start = time.perf_counter_ns()
        with localcontext() as context:
            context.prec = 60
            result = fn()
        if name == "documents":
            change = proposal(raw, result)
            if change:
                result["proposal"] = change[0]
        elapsed = time.perf_counter_ns() - start
        out[name] = result
        yield {
            "stage": name,
            "ms": round(elapsed / 1e6, 6),
            "basis": sources,
            "data": result,
        }
