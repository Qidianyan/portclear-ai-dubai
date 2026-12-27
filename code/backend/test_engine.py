import asyncio
import json
from decimal import Decimal as D

import httpx
import pytest
from cases import CASES
from catalog import classify
from documents import parse
from engine import UN, run
from main import app

steel, alu, pv, strip, oman, egypt = [r[-1] for r in CASES]


def calc(t, **kwargs):
    rows = list(run(t, **kwargs))
    assert [x["stage"] for x in rows] == [
        "documents",
        "tariff",
        "carbon",
        "policy",
        "dossier",
    ]
    assert all(x["ms"] > 0 and x["basis"] for x in rows)
    return [x["data"] for x in rows]


def test_steel():
    d, h, c, g, r = calc(steel)
    assert {a["field"] for a in d["issues"]} == {"qty", "net_kg", "terms"}
    assert h["mainland"] is None and c["cost"] is None
    assert g["score"] == 84 and r["decision"] == "Hold"
    corrected = (
        steel.replace("7 coils", "8 coils")
        .replace("159.8", "160")
        .replace("Terms: CIF", "Terms: FOB")
    )
    d, h, c, g, r = calc(corrected)
    assert h["cif"] == 132000 and h["conditional_difference"] == 6600
    assert c["default"]["direct"] == D("564.08") and c["cost"] == D("25368.59")
    assert c["markup_effect"] == D("3864.46")


def test_aluminium():
    d, h, c, g, _r = calc(alu)
    assert d["issues"][0]["detail"] == "USD vs EUR"
    assert h["mainland"] is None and g["status"] == "Hold"
    h = calc(alu.replace("EUR", "USD"))[1]
    assert h["mainland"] == 14400 and h["supervised_reexport"] == 0
    assert c["supplier"]["footprint"] == D("167.04")
    assert c["supplier"]["certificates"] == D("31.8528")
    assert c["evidence_delta"] == D("25911.48")
    assert c["cost"] == D("28311.91")
    assert c["supplier"]["cost"] == D("2400.43")


def test_inverter():
    _d, h, c, g, _r = calc(pv)
    assert h["mainland"] is None and c["cost"] is None
    assert {"origin", "gross_kg", "preference", "dual use"} <= {
        a["field"] for a in g["actions"]
    }
    repaired = pv.replace("Origin UAE", "Origin CN").replace("7,200", "7,020")
    h = calc(repaired)[1]
    assert h["general_5pct"] == 11500 and h["mainland"] is None


def test_sensitive():
    _d, _h, c, g, _r = calc(strip)
    assert g["score"] == 100 and c["cost"] is None
    c = calc(strip.replace("59800", "61000"))[2]
    assert c["supplier"] is None and c["cost"] == D("26730.57")
    assert any(i["field"] == "mass" for i in g["actions"])


def test_limit():
    t = (
        alu.replace("96,000", "50,000")
        .replace("96 MT", "50 MT")
        .replace("96000", "50000")
    )
    assert calc(t)[2]["cost"] == 0
    assert calc(t, prior=D(".001"))[2]["cost"] == D("14745.79")


def test_un():
    g = calc(alu.replace("Rijn Arcade BV", "A.D.F."))[3]
    assert UN["entries"] >= 1000 and g["un_matches"][0]["ref"] == "CDe.001"
    assert g["score"] == 100


@pytest.mark.parametrize(
    "key", ["Verification ref", "Period", "SEFA", "Installation", "OPERATOR REPORT"]
)
def test_incomplete(key):
    assert calc(alu.replace(key, "Missing"))[2]["supplier"] is None


@pytest.mark.parametrize(
    "t",
    [
        steel.replace("Freight", "Charges"),
        pv.replace("Customs CIF", "Estimate"),
        alu + steel,
        alu.replace("7604.21.00", "72091790"),
    ],
)
def test_block(t):
    assert calc(t)[1]["mainland"] is None


def test_unknown():
    assert calc("ABC XYZ")[2]["cost"] is None
    assert calc(alu.replace("China", "Brazil"))[2]["cost"] is None


def test_price_and_indirect():
    a = calc(alu.replace("1.260", "20.99"), price=D(100))[2]
    assert a["supplier"]["cost"] == D("3185.28")
    assert a["supplier"]["footprint"] > 2000


@pytest.mark.parametrize(
    "text,code",
    [
        ("solar inverter 55 kW", "850440"),
        ("extruded hollow aluminum alloy profile", "76042100"),
        ("Li-ion battery", "85076000"),
        ("centrifugal water pump", "841370"),
        ("unknown", None),
    ],
)
def test_rank(text, code):
    assert classify(text, None)["suggested"] == code


def test_negative():
    assert "net_kg" not in parse("net: -4 kg")["values"]


def test_http():
    async def check():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://localhost"
        ) as client:
            assert len((await client.get("/api/cases")).json()) == 6
            assert (
                await client.post("/api/read", content=b"%PDF-bad")
            ).status_code == 422
            assert (await client.post("/api/read", content=alu.encode())).json()[
                "text"
            ] == alu
            for body in (
                {"text": ""},
                {"text": alu, "price": -1},
                {"text": alu, "prior": -1},
            ):
                assert (await client.post("/api/run", json=body)).status_code == 422
            result = await client.post("/api/run", json={"text": alu})
            rows = [json.loads(s) for s in result.iter_lines()]
            assert len(rows) == 5 and rows[2]["data"]["cost"] == "28311.91"

    asyncio.run(check())


clean = alu.replace("EUR", "USD")


@pytest.mark.parametrize(
    "bad",
    [
        "-1 kg",
        "1 tons",
        "1 lb",
        "1 kg extra",
        "0 kg",
        "1.2.3 t",
        "1e4 kg",
        "12,34 kg",
        "100",
        "1.2345678 t",
    ],
)
def test_bad_weight(bad):
    _d, _h, c, g, _ = calc(clean.replace("96,000 kg", bad))
    assert c["cost"] is None and g["status"] == "Hold"


@pytest.mark.parametrize(
    "code",
    [
        "",
        "7604.21.00.00",
        "760421000000",
        "76042100X",
        "12345678",
        "72091790",
        "76042101",
    ],
)
def test_no_invented_code(code):
    h, c = calc(clean.replace("7604.21.00", code))[1:3]
    assert not h["mainland"] and c["cost"] is None


def test_hs6_only():
    h, c = calc(clean.replace("7604.21.00", "760421"))[1:3]
    assert h["cn8"] is None and c["cost"] is None and h["hs6"] == "760421"


@pytest.mark.parametrize(
    "extra",
    [
        "Verification ref: second",
        "Period: 2025",
        "Installation: other",
        "Indirect: 9",
        "SEFA: 1",
        "Direct: 0.5 kg",
        "Verification ref: -",
    ],
)
def test_supplier_conflict(extra):
    c = calc(clean + "\n" + extra)[2]
    assert c["supplier"] is None and c["cost"] == D("28311.91")


@pytest.mark.parametrize(
    "extra",
    [
        "Currency: JPY",
        "Customs CIF: 403",
        "Total: 0",
        "Freight: EUR 15",
        "Shipment ref: Z-004",
        "Terms: FOB",
        "Currency: CAD",
        "Goods: spare parts",
        "Invoice total: USD 288000",
        "Insurance: 10 | Insurance: 15",
        "CIF Rotterdam",
    ],
)
def test_duty_withheld(extra):
    assert calc(clean + "\n" + extra)[1]["mainland"] is None


def test_mena():
    assert calc(oman)[2]["cost"] is None
    t = oman.replace("OM-035", "OM-053")
    assert calc(t)[2]["cost"] == 0
    d, h, c, _, _ = calc(t, prior=D(".000001"))
    assert c["source"]["sheet"] == "Oman" and c["source"]["row"] == 19
    assert h["mainland"] == D("6868.50") and c["cost"] == D("3011.86")
    d, h, c, _g, _r = calc(egypt)
    assert c["supplier"] is None and c["cost"] == D("9168.95")
    assert d["normalizations"][0]["operation"] == "Unicode NFKC"


def test_japan():
    c = calc(clean.replace("China", "Japan").replace("Origin CN", "Origin JP"))[2]
    assert c["route"] == "(L)" and c["benchmark"] == D("0.152")


def test_receipt():
    a = calc(clean)[-1]
    assert a["receipt_sha256"] == calc(clean)[-1]["receipt_sha256"]
    assert a["reference"] != calc(clean, price=D(77))[-1]["reference"]
    assert a["reference"] != calc(clean, prior=D(1))[-1]["reference"]


def test_confirm():
    from fastapi.testclient import TestClient

    with TestClient(app) as client:

        def send(**params):
            return client.post("/api/run", json=dict(text=alu, **params))

        parent = json.loads(send().text.splitlines()[-1])["data"]
        code = parent["receipt_sha256"]
        assert send(confirm=code, price=100).status_code == 409
        rows = [json.loads(i)["data"] for i in send(confirm=code).iter_lines()]
        assert rows[1]["mainland"] == "14400.00"
        assert (
            rows[-1]["receipt"]["revision"]["original_sha256"]
            == parent["receipt"]["input_sha256"]
        )
        assert (
            rows[-1]["decision"] == "Review"
            and rows[3]["actions"][0]["field"] == "verification"
        )
        for txt in ["    ", "abc\uffff", "abc\x00"]:
            assert client.post("/api/run", json={"text": txt}).status_code == 422
        assert client.post("/api/read", content=b"a" * 2000001).status_code == 413
        assert (
            client.post("/api/read", content=iter([b"a" * 1000001] * 2)).status_code
            == 413
        )
        assert (
            client.post("/api/run", json={"text": alu, "prior": "NaN"}).status_code
            == 422
        )


@pytest.mark.parametrize(
    "t",
    [
        steel.replace("1250", "500"),
        steel.replace("0.8", "2.8"),
        steel.replace("1250 x 0.8 mm", "thickness 1.4 mm"),
        strip.replace("Ni 8%", "Ni 1.5%"),
        strip.replace("1.5 mm", "0.8 mm"),
        clean.replace("hollow", "solid"),
        oman.replace("solid", "hollow"),
    ],
)
def test_dimensions(t):
    _, h, c, _, _ = calc(t)
    assert h["technical_conflicts"] and h["mainland"] is None and c["cost"] is None


def test_extreme_precision():
    x = (
        clean.replace("96,000 kg", "999999999999 t")
        .replace("96 MT", "999999999999 t")
        .replace("96000 kg", "999999999999 t")
    )
    x = (
        x.replace("97,440 kg", "999999999999 t")
        .replace("97.44 MT", "999999999999 t")
        .replace("0.480", "999999999999.999999")
    )
    c = calc(x, price=D(10000))[2]
    assert c["supplier"]["cost"] == D("9999999999988517990000001482.01")


def test_watch(tmp_path):
    from watch import build, digest

    doc = tmp_path / "small.xml"
    doc.write_text("<LIST/>")
    with pytest.raises(ValueError):
        build(doc)
    doc.write_text(
        "<LIST><ENTITIES><ENTITY><FIRST_NAME>Alpha</FIRST_NAME><REFERENCE_NUMBER>ref</REFERENCE_NUMBER><ALIAS_NAME>Beta</ALIAS_NAME></ENTITY></ENTITIES></LIST>"
    )
    index = build(doc)["index"]
    assert index[digest("A.L.P.H.A.")] == index[digest("Beta")] == ["ref"]


def test_pdf_edges():
    from io import BytesIO

    from main import HTTPException, extract
    from pypdf import PdfWriter

    for pages in [1, 21]:
        doc = PdfWriter()
        for _ in range(pages):
            doc.add_blank_page(100, 100)
        buf = BytesIO()
        doc.write(buf)
        with pytest.raises(HTTPException):
            extract(buf.getvalue())


def test_statement_boundaries():
    for bad in [
        "Net: 1 bananas",
        "Freight: USD 100 EUR",
        "Qty: 1.2",
        "USD total 4",
        "Goods: pump and steel",
        "Origin: unknown",
        "Qty: x",
        "HS:",
        "Incoterms: DAP",
        "Origin XYZ",
    ]:
        assert parse(bad)["issues"]
    t = clean.replace("China", "UAE").replace("Origin CN", "Origin AE")
    assert calc(t)[1]["mainland"] is None
    assert (
        calc(clean.replace("USD 288,000.00", "USD 288,000.00 | Customs CIF: 50"))[1][
            "mainland"
        ]
        is None
    )
    assert calc(pv.replace("AE", "NL"))[2]["cost"] is None


def test_catalogue_factor_matrix():
    from fractions import Fraction as F

    from catalog import PRODUCTS
    from engine import RULES

    for cn, items in RULES["factors"].items():
        for iso, row in items.items():
            t = f"Goods: {PRODUCTS[cn].split('|')[0]} | CN: {cn} | Origin: {iso} | Destination: NL | Net: 60 t | Gross: 62 t | Qty: 6 | Total: USD 100000 | CIF Jebel Ali"
            c = calc(t)[2]
            fraction = (
                max(F(0), F(row["base"]) * 11 / 10 - F(row["benchmark"]) * 39 / 40)
                * 60
                * 7536
            )
            assert int(c["cost"] * 100) == int(fraction + F(1, 2)), (cn, iso)


def test_pdf_text():
    from io import BytesIO

    from main import HTTPException, extract
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    pdf = PdfWriter()
    page = pdf.add_blank_page(300, 300)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 12 Tf 24 90 Td (Net: 1 t) Tj ET")
    page[NameObject("/Contents")] = content
    out = BytesIO()
    pdf.write(out)
    assert extract(out.getvalue())["text"].strip() == "Net: 1 t"
    with pytest.raises(HTTPException):
        extract(b"   ")


def test_index_persistence(tmp_path):
    from watch import refresh

    doc = tmp_path / "list.xml"
    target = tmp_path / "index.json"
    for fragment in [
        "<FIRST_NAME>XYZ</FIRST_NAME>",
        "<FIRST_NAME>XYZ</FIRST_NAME><REFERENCE_NUMBER>A</REFERENCE_NUMBER>",
    ]:
        doc.write_text(
            "<LIST><ENTITIES><ENTITY>" + fragment + "</ENTITY></ENTITIES></LIST>"
        )
        with pytest.raises(ValueError):
            refresh(doc, target)
        assert not target.exists()
    doc.write_text(
        doc.read_text().replace("<LIST>", '<LIST dateGenerated="2026-01-01">')
    )
    refresh(doc, target)
    assert json.loads(target.read_text())["entries"] == 1


def test_currency_guard():
    from main import HTTPException, Input, execute

    assert "proposal" not in calc(alu.replace("Currency EUR", "Currency # EUR"))[0]
    t = alu + "\nCurrency AED\n\n"
    with pytest.raises(HTTPException) as err:
        execute(Input(text=t, confirm=calc(t)[-1]["receipt_sha256"]))
    assert err.value.status_code == 409
    t = (
        pv.replace("Destination: AE", "Destination: NL")
        .replace("Origin UAE", "Origin CN")
        .replace("7,200", "7,020")
    )
    assert calc(t)[2]["status"] == "Outside metal scope"
    assert calc(clean + "\n   |  ")[1]["mainland"] == 14400


def test_api_only_build(tmp_path):
    from main import FastAPI, mount_client

    api = FastAPI()
    count = len(api.routes)
    mount_client(api, tmp_path / "absent")
    assert len(api.routes) == count
    mount_client(api, tmp_path)
    assert len(api.routes) == count + 1


def test_watch_command(tmp_path, monkeypatch):
    import runpy
    import sys

    import watch

    src = tmp_path / "names.xml"
    target = tmp_path / "out.json"
    src.write_text(
        '<LIST dateGenerated="2026-01-01"><ENTITIES><ENTITY><FIRST_NAME>Alpha</FIRST_NAME><REFERENCE_NUMBER>A</REFERENCE_NUMBER></ENTITY></ENTITIES></LIST>'
    )
    monkeypatch.setattr(sys, "argv", [watch.__file__, str(src), str(target)])
    runpy.run_path(watch.__file__, run_name="__main__")
    assert json.loads(target.read_text()) == watch.build(src)


def test_dimensional_boundaries():
    text = steel.replace("1250 x 0.8 mm", "width 600 mm thickness 0.5 mm")
    assert not calc(text)[1]["technical_conflicts"]
    assert parse("Qty 4")["values"]["qty"] == 4


@pytest.mark.parametrize(
    "description",
    [
        "stainless steel chair",
        "steel door",
        "solid steel bolt",
        "pump seal",
        "steel",
        "used for centrifugal pumps",
        "scrap from hollow aluminium profiles",
        "aluminium",
        "profiles",
    ],
)
def test_rank_abstains(description):
    assert classify(description, None)["suggested"] is None


def test_bilingual_records():
    arabic = """\u0641\u0627\u062a\u0648\u0631\u0629 \u062a\u062c\u0627\u0631\u064a\u0629 EG-76
\u0627\u0644\u0628\u0627\u0626\u0639: EG | \u0627\u0644\u0645\u0634\u062a\u0631\u064a: NL
\u0648\u0635\u0641 \u0627\u0644\u0628\u0636\u0627\u0639\u0629: aluminium alloy hollow profiles
\u0631\u0645\u0632 \u0627\u0644\u062a\u0639\u0631\u0641\u0629: \u0667\u0666\u0660\u0664\u0662\u0661\u0660\u0660 | \u0628\u0644\u062f \u0627\u0644\u0645\u0646\u0634\u0623: \u0645\u0635\u0631 | \u0627\u0644\u0648\u062c\u0647\u0629: \u0647\u0648\u0644\u0646\u062f\u0627
\u0634\u0631\u0648\u0637 \u0627\u0644\u062a\u0633\u0644\u064a\u0645: CIF Jebel Ali | \u0627\u0644\u0645\u0628\u0644\u063a: USD \u0661\u0669\u0668\u066c\u0666\u0660\u0660
\u0627\u0644\u0643\u0645\u064a\u0629: \u0665\u0662 | \u0627\u0644\u0648\u0632\u0646 \u0627\u0644\u0635\u0627\u0641\u064a: \u0666\u0665 \u0637\u0646 | \u0627\u0644\u0648\u0632\u0646 \u0627\u0644\u0625\u062c\u0645\u0627\u0644\u064a: \u0666\u0666\u066b\u0664 \u0637\u0646
\u0627\u0644\u0627\u0633\u062a\u062e\u062f\u0627\u0645 \u0627\u0644\u0646\u0647\u0627\u0626\u064a: curtain walls
\u0642\u0627\u0626\u0645\u0629 \u0627\u0644\u062a\u0639\u0628\u0626\u0629 EG-76
\u0627\u0644\u0643\u0645\u064a\u0629: 52 | \u0627\u0644\u0648\u0632\u0646 \u0627\u0644\u0635\u0627\u0641\u064a: 65000 \u0643\u062c\u0645 | \u0627\u0644\u0648\u0632\u0646 \u0627\u0644\u0625\u062c\u0645\u0627\u0644\u064a: 66400 \u0643\u063a
\u0634\u0647\u0627\u062f\u0629 \u0627\u0644\u0645\u0635\u0646\u0639
\u0631\u0642\u0645 \u0627\u0644\u0635\u0647\u0631: EG-02 | \u0627\u0644\u062f\u0631\u062c\u0629: 6082"""
    d, h, c, _, _ = calc(arabic)
    assert not d["issues"] and h["mainland"] == 9930 and c["cost"] == D("9168.95")
    assert calc(arabic.replace("65000", "64000"))[2]["cost"] is None
    chinese = """\u5546\u4e1a\u53d1\u7968 SH-01
\u5356\u65b9：\u7532 | \u4e70\u65b9：\u4e59
\u54c1\u540d：\u51b7\u8f67\u94a2\u5377 | \u6d77\u5173\u7f16\u7801：72091790 | \u539f\u4ea7\u5730：\u4e2d\u56fd | \u76ee\u7684\u5730：\u8377\u5170
\u6570\u91cf：8 \u5377 | \u51c0\u91cd：160 \u5428 | \u6bdb\u91cd：162.4 \u5428
\u8d38\u6613\u672f\u8bed：FOB Shanghai | \u91d1\u989d：USD 126400 | \u8fd0\u8d39：5100 | \u4fdd\u9669\u8d39：500
\u6700\u7ec8\u7528\u9014：\u51b2\u538b
\u88c5\u7bb1\u5355 SH-01
\u6570\u91cf：8 \u5377 | \u51c0\u91cd：160000 \u5343\u514b | \u6bdb\u91cd：162400 \u516c\u65a4"""
    d, h, c, _g, _r = calc(chinese)
    assert not d["issues"] and h["mainland"] == 6600 and c["cost"] == D("25368.59")


@pytest.mark.parametrize(
    "text,code",
    [
        ("centrifugal pump housing", "841370"),
        ("lithium ion battery charger", "85076000"),
        ("solar panel installation kit", "85414300"),
        ("\u5149\u4f0f\u9006\u53d8\u5668\u914d\u4ef6", "850440"),
    ],
)
def test_accessory_no_duty(text, code):
    doc = f"Goods: {text} | HS: {code} | Qty: 3 | Total: USD 2000 | CIF Jebel Ali | Origin: CN | Destination: AE"
    _, tax, _, guard, _ = calc(doc)
    assert tax["mainland"] is None and guard["status"] == "Hold"


@pytest.mark.parametrize(
    "label", ["Invoice currency", "INVOICE   CURRENCY", "Invoice Currency"]
)
def test_invoice_currency_is_not_another_shipment(label):
    text = alu.replace("Currency EUR", "Currency USD").replace(
        "CIF Jebel Ali", label + ": AED | CIF Jebel Ali"
    )
    docs, tax, carbon, guard, _ = calc(text)
    assert {i["field"] for i in docs["issues"]} == {"currency"}
    assert tax["mainland"] is None and carbon["cost"] == D("28311.91")
    assert next(a for a in guard["actions"] if a["field"] == "currency")["lines"] == [
        5,
        9,
    ]


@pytest.mark.parametrize(
    "term", ["CIF Jebel Ali", "FOB Shenzhen | Freight 2100 | Insurance 300"]
)
def test_explicit_cif_conflict_has_invoice_evidence(term):
    text = (
        alu.replace("Currency EUR", "Currency USD")
        .replace("CIF Jebel Ali", term)
        .replace("End use:", "Customs CIF: USD 288001\nEnd use:")
    )
    _, tax, carbon, guard, _ = calc(text)
    assert tax["mainland"] is None and carbon["cost"] == D("28311.91")
    assert next(a for a in guard["actions"] if a["field"] == "cif")["lines"] == [5, 7]
    assert guard["status"] == "Hold"


def test_trace_rejected_field_and_duplicate_total():
    text = clean.replace("96 MT", "96 tons").replace(
        "End use:", "Total: USD 288000\nEnd use:"
    )
    _, _, _, guard, _ = calc(text)
    lines = {a["field"]: a["lines"] for a in guard["actions"]}
    assert lines["scope"] == [3, 5, 7]
    assert lines["net_kg"] == [6, 10, 12]


def test_collapsed_invoice_columns_retain_exact_line():
    text = clean.replace(
        "Qty: 96 bundles | NET WT 96,000 kg | GROSS WT 97,440 kg",
        "Qty: 96 bundles NET WT: 96,000 kg GROSS WT: 97,440 kg",
    )
    doc, h, c, _, _ = calc(text)
    assert h["mainland"] == D(14400) and c["cost"] == D("28311.91")
    assert any(
        item["line"] == 6 and "columns" in item["operation"]
        for item in doc["normalizations"]
    )
    assert parse("Country of origin: China Destination: NL")["values"] == {
        "origin": "CN",
        "destination": "NL",
    }


def test_unsafe_presentation_order_withholds_even_valid_invoice():
    _, h, c, g, _ = calc(clean + "\n\u0669\u0666：\u0627ﻟﻛﻣﯾﺔ bundles")
    assert h["mainland"] is None and c["cost"] is None and g["status"] == "Hold"
    assert any("reading order" in a["detail"] and a["lines"] for a in g["actions"])


def test_cjk_label_after_alloy_percentage():
    v = parse("\u54c1\u540d = stainless sheet Ni 8.1%\u6d77\u5173\u7f16\u7801 = 7219.33.10")["values"]
    assert v == {"goods": "stainless sheet Ni 8.1%", "hs": "72193310"}
