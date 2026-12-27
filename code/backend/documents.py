import re
import unicodedata
from decimal import Decimal as D
from hashlib import sha256
from itertools import pairwise

NUMBER = r"(?<![-\d.])(?:\d{1,3}(?:,\d{3}){1,3}|\d{1,12})(?:\.\d{1,6})?(?![\d.,])"
CUR = r"USD|EUR|AED|CNY|GBP|INR|JPY|SGD"
FIELDS = {
    "goods": "goods|description|commodity|product|\u54c1\u540d",
    "qty": "qty|quantity|\u6570\u91cf",
    "net_kg": r"net(?:\s*(?:weight|wt))?|n\.?\s*w\.?|\u51c0\u91cd",
    "gross_kg": r"gross(?:\s*(?:weight|wt))?|g\.?\s*w\.?|\u6bdb\u91cd",
    "amount": "invoice total|total amount|total value|amount|total|\u91d1\u989d",
    "cif": "customs cif|cif value",
    "freight": "freight",
    "insurance": "insurance",
    "origin": r"country of origin|origin|made in|\u539f\u4ea7\u5730",
    "destination": "destination|dest",
    "hs": "hs code|hs|cn code|cn",
    "seller": "seller|supplier|exporter",
    "buyer": "buyer|consignee|importer",
    "end_use": "end use|end-use",
    "heat": "heat",
    "lot": "lot",
    "grade": "grade",
    "installation": "installation",
    "verification": "verification ref|verifier ref",
    "period": "period",
    "sefa": "sefa",
    "direct": "direct(?: emissions)?",
    "indirect": "indirect(?: emissions)?",
}
NAMES = {
    "EGYPT": "EG",
    "OMAN": "OM",
    "BAHRAIN": "BH",
    "SAUDI ARABIA": "SA",
    "UNITED ARAB EMIRATES": "AE",
    "TÜRKIYE": "TR",
    "TURKEY": "TR",
    "CHINA": "CN",
    "PRC": "CN",
    "INDIA": "IN",
    "JAPAN": "JP",
    "UAE": "AE",
    "DUBAI": "AE",
    "ROTTERDAM": "NL",
    "NETHERLANDS": "NL",
    "\u4e2d\u56fd": "CN",
}
HEAD = {
    "invoice": r"(?:commercial )?invoice(?! total)\b|\u5546\u4e1a\u53d1\u7968",
    "packing": r"packing\s*list|\u88c5\u7bb1\u5355",
    "mtc": "mtc|mill test certificate|\u6750\u8d28\u8bc1\u660e",
    "operator": "operator report|emissions report",
}
FIELDS.update(
    currency=r"(?:invoice\s+)?currency",
    terms="terms|incoterms",
    shipment="invoice ref|shipment ref",
)
# Labelled Arabic/English trade records, with ISO currency and HS/CN codes.
HEAD["invoice"] += "|\u0641\u0627\u062a\u0648\u0631\u0629 \u062a\u062c\u0627\u0631\u064a\u0629"
HEAD["packing"] += "|\u0642\u0627\u0626\u0645\u0629 \u0627\u0644\u062a\u0639\u0628\u0626\u0629"
HEAD["mtc"] += "|\u0634\u0647\u0627\u062f\u0629 \u0627\u0644\u0645\u0635\u0646\u0639"
for field, labels in {
    "goods": "\u0627\u0644\u0628\u0636\u0627\u0639\u0629|\u0648\u0635\u0641 \u0627\u0644\u0628\u0636\u0627\u0639\u0629",
    "origin": "\u0628\u0644\u062f \u0627\u0644\u0645\u0646\u0634\u0623|\u0627\u0644\u0645\u0646\u0634\u0623",
    "destination": "\u0627\u0644\u0648\u062c\u0647\u0629|\u76ee\u7684\u5730",
    "seller": "\u0627\u0644\u0628\u0627\u0626\u0639|\u5356\u65b9",
    "buyer": "\u0627\u0644\u0645\u0634\u062a\u0631\u064a|\u4e70\u65b9",
    "end_use": "\u0627\u0644\u0627\u0633\u062a\u062e\u062f\u0627\u0645 \u0627\u0644\u0646\u0647\u0627\u0626\u064a|\u6700\u7ec8\u7528\u9014",
    "amount": "\u0625\u062c\u0645\u0627\u0644\u064a \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629|\u0627\u0644\u0645\u0628\u0644\u063a",
    "currency": "\u0627\u0644\u0639\u0645\u0644\u0629|\u5e01\u79cd",
    "terms": "\u0634\u0631\u0648\u0637 \u0627\u0644\u062a\u0633\u0644\u064a\u0645|\u8d38\u6613\u672f\u8bed",
    "qty": "\u0627\u0644\u0643\u0645\u064a\u0629",
    "net_kg": "\u0627\u0644\u0648\u0632\u0646 \u0627\u0644\u0635\u0627\u0641\u064a",
    "gross_kg": "\u0627\u0644\u0648\u0632\u0646 \u0627\u0644\u0625\u062c\u0645\u0627\u0644\u064a",
    "hs": "\u0631\u0645\u0632 \u0627\u0644\u062a\u0639\u0631\u0641\u0629|\u6d77\u5173\u7f16\u7801",
    "freight": "\u0627\u0644\u0634\u062d\u0646|\u8fd0\u8d39",
    "insurance": "\u0627\u0644\u062a\u0623\u0645\u064a\u0646|\u4fdd\u9669\u8d39",
    "heat": "\u0631\u0642\u0645 \u0627\u0644\u0635\u0647\u0631|\u7089\u53f7",
    "grade": "\u0627\u0644\u062f\u0631\u062c\u0629|\u724c\u53f7",
}.items():
    FIELDS[field] += "|" + labels
NAMES.update(
    {
        "\u0639\u0645\u0627\u0646": "OM",
        "\u0645\u0635\u0631": "EG",
        "\u0627\u0644\u0635\u064a\u0646": "CN",
        "\u0627\u0644\u0625\u0645\u0627\u0631\u0627\u062a": "AE",
        "\u0647\u0648\u0644\u0646\u062f\u0627": "NL",
        "\u8377\u5170": "NL",
        "\u963f\u8054\u914b": "AE",
    }
)
DIGITS = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9\u066b\u066c", "01234567890123456789.,")
LABELS = {
    k: re.compile(r"^(?:" + rx + r")(?![a-z])\s*[:=#,]?\s*", re.IGNORECASE)
    for k, rx in FIELDS.items()
}
# Detect explicit field boundaries after PDF extraction collapses tabs.
# Consume labels in full so "Country of origin:" cannot split at "origin:".
COLUMN = re.compile(
    r"(?<![^\s%])(?:" + "|".join(FIELDS.values()) + r")\s*[:=]", re.IGNORECASE
)
PRICE_FIELDS = {"cif", "amount", "freight", "insurance"}
INTENSITIES = {"direct", "indirect", "sefa"}


NUMERIC = PRICE_FIELDS | INTENSITIES | {"qty", "net_kg", "gross_kg"}


def parse(raw):
    rows, problems, transforms = [], [], []
    seen = set()
    doc = "invoice"

    def add(key, value):
        rows.append({"field": key, "value": value, "source": doc, "line": line})

    def warn(field, detail, action, points=12):
        problems.append(
            {"field": field, "detail": detail, "action": action, "points": points}
        )

    def invalid(k):
        warn(
            k,
            f"Invalid {doc} field on line {line}",
            "Check label, value, decimal point and units with issuer.",
            40,
        )
        problems[-1]["lines"] = [line]

    unsafe_order = False
    for line, original in enumerate(raw.splitlines(), 1):
        if not unsafe_order and re.search(r"[ﭐ-﷿ﹰ-ﻼ]", original):
            unsafe_order = True
            warn(
                "scope",
                "Arabic presentation forms: check PDF reading order",
                "Compare with the original. Supply verified logical-order UTF-8 fields before estimating.",
                50,
            )
            problems[-1]["lines"] = [line]
        s = unicodedata.normalize("NFKC", original).translate(DIGITS).strip()
        if original.strip() != s:
            transforms.append(
                {
                    "line": line,
                    "operation": "Arabic digits and separators"
                    if original.translate(DIGITS) != original
                    else "Unicode NFKC",
                    "before": original.strip(),
                    "after": s,
                }
            )
        # Tight PDF columns may join a Latin unit to a Chinese field label.
        spaced = re.sub(
            r"(?i)(?<=\d)(\s*(?:mt|kg|t|pcs|coils|bundles))(?=(?:\u51c0\u91cd|\u6bdb\u91cd|\u6570\u91cf|\u91d1\u989d|\u6d77\u5173\u7f16\u7801)\s*[:=])",
            r"\1 ",
            s,
        )
        if spaced != s:
            transforms.append(
                {
                    "line": line,
                    "operation": "Metric field boundary",
                    "before": s,
                    "after": spaced,
                }
            )
            s = spaced
        if not re.search(r"[|;\t]", s):
            matches = list(COLUMN.finditer(s))
            if len(matches) > 1 and matches[0].start() == 0:
                before = s
                edges = [m.start() for m in matches] + [len(s)]
                s = "| ".join(s[a:b] for a, b in pairwise(edges))
                transforms.append(
                    {
                        "line": line,
                        "operation": "Labelled columns",
                        "before": before,
                        "after": s,
                    }
                )
        for cell in re.split(
            r"[|;\t]|,(?=\s*(?:qty|net|gross|amount|origin|terms|currency|destination|hs|cn)\b)",
            s,
            flags=re.IGNORECASE,
        ):
            cell = cell.strip()
            if not cell:
                continue
            header = next(
                (k for k, rx in HEAD.items() if re.match(rx, cell, re.IGNORECASE)), None
            )
            if header and not re.match(
                r"invoice\s+(ref|total|currency)\b", cell, re.IGNORECASE
            ):
                if header in seen:
                    warn(
                        "scope",
                        "Repeated " + header,
                        "Separate shipments and remove duplicate reports.",
                        50,
                    )
                doc = header
                seen.add(doc)
                ref = re.sub(
                    "^(?:" + HEAD[doc] + ")", "", cell, flags=re.IGNORECASE
                ).strip(" /:#")
                if doc in ("invoice", "packing") and re.fullmatch(
                    r"(?=.*\d)[\w.-]+", ref
                ):
                    add("shipment", ref)
                continue
            if re.fullmatch(
                r"(?:FOB|DDP|CIF)(?:\s+.*)?", cell, re.IGNORECASE
            ) and not cell.lower().startswith("cif value"):
                cell = "Terms: " + cell
            for k, pattern in LABELS.items():
                m = pattern.match(cell)
                if m:
                    break
            else:
                if re.search(
                    r"\b(?:total|goods|amount|cn|hs|net|gross|qty|cif|fob|ddp|freight|insurance|currency)\b",
                    cell,
                    re.IGNORECASE,
                ) or re.match(r"\d+\s*[.)]", cell):
                    warn(
                        "scope",
                        f"Unparsed trade field on line {line}",
                        "Split into labelled fields and one item.",
                        50,
                    )
                continue
            rest = cell[m.end() :].strip()
            if not rest or len(rest) > 300:
                invalid(k)
                continue
            if k in PRICE_FIELDS and doc != "invoice":
                invalid(k)
                continue
            if k in NUMERIC:
                n = re.fullmatch(
                    r"(?:(?P<cur>"
                    + CUR
                    + r")\s*)?(?P<num>"
                    + NUMBER
                    + r")\s*(?P<unit>[a-z0-9₂/\u0643\u063a\u062c\u0645\u0637\u0646\u516c\u65a4\u5343\u514b\u5428\u4ef6\u5377]+)?",
                    rest,
                    re.IGNORECASE,
                )
                if not n:
                    invalid(k)
                    continue
                unit = (n["unit"] or "").lower().replace("₂", "2")
                value = D(n["num"].replace(",", ""))
                if (not value and k not in INTENSITIES | {"insurance", "freight"}) or (
                    n["cur"] and k not in PRICE_FIELDS
                ):
                    invalid(k)
                    continue
                if k.endswith("_kg"):
                    if unit in ("mt", "t", "tonne", "tonnes", "\u0637\u0646", "\u5428"):
                        value *= 1000
                        transforms.append(
                            {
                                "line": line,
                                "operation": k,
                                "before": rest,
                                "after": f"{value} kg",
                            }
                        )
                    elif unit not in (
                        "kg",
                        "kgs",
                        "kilograms",
                        "kilogram",
                        "\u0643\u063a",
                        "\u0643\u062c\u0645",
                        "\u516c\u65a4",
                        "\u5343\u514b",
                    ):
                        invalid(k)
                        continue
                elif k in PRICE_FIELDS:
                    if unit and (
                        n["cur"] or not re.fullmatch(CUR, unit, re.IGNORECASE)
                    ):
                        invalid(k)
                        continue
                    if n["cur"] or unit:
                        add("currency", (n["cur"] or unit).upper())
                elif k in INTENSITIES:
                    if unit not in ("", "tco2e/t", "tco2eq/t"):
                        invalid(k)
                        continue
                else:  # Quantity is the only remaining numeric field.
                    if value != int(value) or unit not in (
                        "",
                        "\u4ef6",
                        "\u5377",
                        "pc",
                        "pcs",
                        "bundles",
                        "bundle",
                        "coils",
                        "coil",
                        "sheets",
                        "units",
                        "pieces",
                        "cartons",
                        "pallets",
                    ):
                        invalid(k)
                        continue
                    if unit:
                        add("package", unit.rstrip("s"))
                add(k, value)
            elif k == "hs":
                if re.fullmatch(r"[0-9]{4}[. ]?[0-9]{2}(?:[. ]?[0-9]{2})?", rest):
                    add(k, re.sub(r"\D", "", rest))
                else:
                    invalid(k)
            elif k in ("origin", "destination"):
                name = rest.upper().rstrip(",.")
                iso = NAMES.get(name, name)
                if not re.fullmatch("[A-Z]{2}", iso):
                    invalid(k)
                else:
                    add(k, iso)
            elif k == "terms":
                term = rest.split()[0].upper()
                if (
                    term not in ("DDP", "FOB", "CIF")
                    or re.search(
                        r"\b(?:FOB|CIF|DDP|USD|EUR|AED|total|qty|net|gross)\b",
                        rest[len(term) :],
                        re.IGNORECASE,
                    )
                    or term == "CIF"
                    and rest.upper()
                    not in (
                        "CIF",
                        "CIF JEBEL ALI",
                        "CIF DUBAI",
                    )
                ):
                    invalid(k)
                else:
                    add(k, term)
            elif k == "currency":
                if re.fullmatch(CUR, rest, re.IGNORECASE):
                    add(k, rest.upper())
                else:
                    invalid(k)
            else:
                if k == "goods" and re.search(
                    r"\b(?:and|plus)\b|[+&]|\b(?:qty|total|hs|cn)\s*[:=]",
                    rest,
                    re.IGNORECASE,
                ):
                    warn(
                        "scope",
                        "Possible multiple items",
                        "Provide one labelled item.",
                        50,
                    )
                add(k, rest)
    values, by = {}, {}
    for r in rows:
        k = r["field"]
        by.setdefault(k, {})[r["value"]] = True
        values.setdefault(k, r["value"])
    for k, options in by.items():
        if len(options) > 1:
            warn(
                k,
                " vs ".join(map(str, list(options)[:5])),
                f"Reconcile {k.replace('_', ' ')} with issuer and obtain signed revisions.",
            )
    for k in (
        "qty",
        "net_kg",
        "gross_kg",
        "terms",
        "currency",
        "amount",
        "origin",
        "goods",
        "destination",
        "seller",
        "buyer",
        "end_use",
        "hs",
    ):
        if not values.get(k):
            warn(
                k,
                "Missing or invalid",
                f"Request {k.replace('_', ' ')} and units from the exporter.",
                6,
            )
    for source in sorted({r["source"] for r in rows}):
        fields = {r["field"]: r["value"] for r in rows if r["source"] == source}
        if fields.get("gross_kg", D("Infinity")) < fields.get("net_kg", 0):
            warn(
                "mass",
                source + " gross below net",
                "Reweigh cargo and reissue packing record.",
                40,
            )
    if not rows:
        warn(
            "input",
            "No recognised fields",
            "Use labelled values, one line or pipe per field.",
            100,
        )
    if not {"qty", "net_kg", "gross_kg"} <= {
        r["field"] for r in rows if r["source"] == "packing"
    }:
        warn(
            "packing",
            "Missing or incomplete packing list",
            "Request signed packing list.",
            8,
        )
    if any(
        sum(
            r["field"] == key and (key == "goods" or r["source"] == "invoice")
            for r in rows
        )
        > 1
        for key in ("goods", "amount")
    ):
        warn(
            "scope",
            "Multiple lines or totals",
            "Split into one invoice line per run.",
            50,
        )
        problems[-1]["lines"] = sorted(
            {r["line"] for r in rows if r["field"] in ("amount", "goods")}
        )
    return {
        "sha256": sha256(raw.encode()).hexdigest(),
        "documents": sorted(seen),
        "values": values,
        "evidence": rows,
        "issues": problems,
        "normalizations": transforms,
    }
