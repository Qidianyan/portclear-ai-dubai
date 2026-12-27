"""Small non-corpus tests for direction, pressure on unit boundaries and fail-closed input."""

import pytest
from documents import parse
from main import HTTPException, extract
from pdf_layout import logical


def test_number_tokens_are_not_reversed():
    pieces = [
        (0, 1, False, "\u0661\u0662\u066c\u0663\u0664\u0665\u066b\u0666\u0667"),
        (0, 70, True, "\u0627\u0644\u0645\u0628\u0644\u063a: "),
        (0, 95, False, " AED"),
    ]
    assert str(parse(logical(pieces))["values"]["amount"]) == "12345.67"


@pytest.mark.parametrize("mass", ["1 MT", "1000kg", "1.0t"])
def test_lost_metric_boundary(mass):
    assert parse("\u51c0\u91cd：" + mass + "\u6bdb\u91cd：1200 kg")["values"]["gross_kg"] == 1200


def test_ambiguous_fields():
    with pytest.raises(ValueError):
        logical([(1, 10, True, "; \u0627\u0644\u062a\u0623\u0645\u064a\u0646: ")])


@pytest.mark.parametrize(
    "blob", [b"%PDF-broken", b"%PDF-1.7\x00", b"%PDF-2.0\n%%EOF", b"\x00"]
)
def test_unusable(blob):
    with pytest.raises(HTTPException) as e:
        extract(blob)
    assert e.value.status_code == 422


def labelled_pdf(extra=b"", marked=True):
    """Build a small text layer with RTL label glyphs and a numeric LTR run."""
    from io import BytesIO

    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=200)
    table = DecodedStreamObject()
    mapping = "\u0661\u0662\u0663\u066b\u0664\u0665" + "\u0627\u0644\u0645\u0628\u0644\u063a:"[::-1]
    codes = "\n".join(f"<{i:02X}> <{ord(c):04X}>" for i, c in enumerate(mapping, 1))
    table.set_data(
        (
            "/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n1 begincodespacerange\n<00> <FF>\nendcodespacerange\n13 beginbfchar\n"
            + codes
            + "\nendbfchar\nendcmap\nend\nend\n"
        ).encode()
    )
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
            NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
            NameObject("/ToUnicode"): writer._add_object(table),
        }
    )
    page["/Resources"][NameObject("/Font")] = DictionaryObject(
        {NameObject("/F"): writer._add_object(font)}
    )
    stream = DecodedStreamObject()
    mark = b"/ReversedChars" if marked else b"/Span"
    stream.set_data(
        b"1 0 0 -1 0 200 cm\nBT /F 12 Tf 1 0 0 -1 10 40 Tm <010203040506> Tj ET\n"
        + extra
        + b"\nBT /F 12 Tf 1 0 0 -1 80 40 Tm "
        + mark
        + b" BMC <0708090A0B0C0D> Tj EMC ET\n"
    )
    page[NameObject("/Contents")] = writer._add_object(stream)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_marked_pdf_with_cmap():
    assert extract(labelled_pdf())["text"] == "\u0627\u0644\u0645\u0628\u0644\u063a: \u0661\u0662\u0663\u066b\u0664\u0665"


@pytest.mark.parametrize(
    "extra, marked",
    [
        (b"3 Tr", True),
        (b"1 0 0 1 1 1 cm", True),
        (b"", False),
        (b"BT /F 12 Tf 1 0 0 -1 10 40 Tm <01> Tj ET", True),
        (b"BT /F 12 Tf 1 0 0 -1 10 43 Tm <01> Tj ET", True),
    ],
)
def test_unsupported_pdf_geometry(extra, marked):
    with pytest.raises(HTTPException) as exc:
        extract(labelled_pdf(extra, marked))
    assert exc.value.status_code == 422


def test_right_aligned_anchor(monkeypatch):
    import pdf_layout

    class Page(dict):
        rotation = 0

    runs = [
        (10, 10, False, "K-91"),
        (10, 40, True, "\u0641\u0627\u062a\u0648\u0631\u0629 \u062a\u062c\u0627\u0631\u064a\u0629 / "),
        (22, 10, False, "USD"),
        (22, 40, False, "\u0663\u0662\u0665\u066b\u0660\u0665"),
        (22, 70, True, "\u0627\u0644\u0645\u0628\u0644\u063a: "),
    ]
    monkeypatch.setattr(pdf_layout, "runs", lambda _: runs)
    assert pdf_layout.recover(Page()).splitlines() == [
        "\u0641\u0627\u062a\u0648\u0631\u0629 \u062a\u062c\u0627\u0631\u064a\u0629 / K-91",
        "\u0627\u0644\u0645\u0628\u0644\u063a: \u0663\u0662\u0665\u066b\u0660\u0665 USD",
    ]
    runs.append((22, 120, False, "99"))
    with pytest.raises(ValueError, match="Uncertain RTL"):
        pdf_layout.recover(Page())
