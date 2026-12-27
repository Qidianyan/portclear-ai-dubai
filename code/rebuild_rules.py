"""Rebuild a small, version-pinned reference set from official publications."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from openpyxl import load_workbook

sources = {
    "defaults": (
        "https://taxation-customs.ec.europa.eu/document/download/1c05d211-80cb-4aaa-8ef0-e08005a95d7e_en?filename=DV%20correcting%20act_final%20update_06.08.xlsx",
        "900583811c7e1194799eb9bdbad2d6d7e1100f5a7d80a664c1584a8fce6f9f35",
    ),
    "benchmarks": (
        "https://taxation-customs.ec.europa.eu/document/download/9877523c-2a02-4926-a211-aefae7cf6d0d_en?filename=CBAM%20Benchmarks_20260206.xlsx",
        "b79108b025e697822f0f59de477fa68066c1c05c228fae2270cd230af84e8a7b",
    ),
    "base": (
        "https://www.trade.gov.ae/documents/d/guest/uae-eurasia_epa",
        "b4b97e63b7ddad901704bfbaf15b4f3ef34e44fc01e94ec68efdb14164da9215",
    ),
}
countries = {
    "CN": "China",
    "IN": "India",
    "JP": "Japan",
    "AE": "United Arab Emirates",
    "BH": "Bahrain",
    "SA": "Saudi Arabia",
    "OM": "Oman",
    "EG": "Egypt",
    "TR": "Türkiye",
}
lines = [
    "72091700",
    "72193300",
    "76042100",
    "76042900",
    "84137000",
    "85015200",
    "85044090",
    "85076000",
    "85414300",
]
codes = ["72091790", "72193310", "76042100", "76042990"]


def rebuild(folder):
    manifest = {}
    for (key, (url, digest)), name in zip(
        sources.items(), ["dv.xlsx", "bm.xlsx", "uae.pdf"]
    ):
        path = folder / name
        if not path.exists():
            subprocess.run(
                ["curl", "-fsSL", "--max-time", "120", url, "-o", path], check=True
            )
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Review updated publication before importing {name}")
        manifest[key] = {"url": url, "sha256": digest}
    pdf = subprocess.check_output(
        ["pdftotext", "-layout", folder / "uae.pdf", "-"], text=True
    )
    rates = {}
    for line in lines:
        matches = [
            (i, m[1])
            for i, page in enumerate(pdf.split("\f"), 1)
            for m in re.finditer(r"^" + line + r"\s[^\n]*?\s(\d+)%", page, re.MULTILINE)
        ]
        if len(matches) != 1:
            raise ValueError((line, matches))
        page, pct = matches[0]
        rates[line[:6]] = {"line": line, "page": page, "percent": pct}
    w = load_workbook(folder / "dv.xlsx", read_only=True, data_only=True)
    bm = load_workbook(folder / "bm.xlsx", read_only=True, data_only=True)
    benchmarks = {}
    for i, (num, _, _, _, val, route) in enumerate(bm["Benchmarks"].values, 1):
        if num is not None:
            code = str(num)
        if code in codes:
            benchmarks[code, route] = {
                "bm_row": i,
                "benchmark": str(val),
                "route": route,
            }
    factors = {}
    for iso, sheet in countries.items():
        for row, (key, _, direct, _, _, route) in enumerate(w[sheet].values, 1):
            if not key or not re.fullmatch(r"\d+,\d+", str(direct)):
                continue
            for code in codes:
                if code.startswith(key.replace(" ", "")):
                    item = benchmarks[code, route or "(1)"]
                    factors.setdefault(code, {})[iso] = dict(
                        sheet=sheet,
                        row=row,
                        group=key,
                        base=direct.replace(",", "."),
                        **item,
                    )
    return {"publications": manifest, "tariff": rates, "factors": factors}


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True, parents=True)
    data = rebuild(folder)
    print(len(data["tariff"]), sum(map(len, data["factors"].values())))
    out = Path(__file__).parent / "backend/rules.json"
    content = json.dumps(data, sort_keys=True, indent=2) + "\n"
    if "--write" in sys.argv:
        out.write_text(content)
    elif out.read_text() != content:
        raise SystemExit("References differ")
