#!/usr/bin/env python3
"""Fill the service-quote Word template and write a preview PDF.

The PDF is rendered in this repo from the merged field values. It is not a
file downloaded from a Noca workspace.
"""

from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "demo" / "templates" / "service-quote.docx"
OUTPUT = ROOT / "demo" / "output"
PAGES_SAMPLES = ROOT / "docs" / "samples"

EACH_OPEN = "{{#each line_items}}"
EACH_CLOSE = "{{/each}}"
IF_RE = re.compile(r"\{\{#if ([a-z0-9_]+)\}\}(.*?)\{\{/if\}\}", re.S)
FIELD_RE = re.compile(r"\{\{([a-z0-9_]+)\}\}")


def xml_escape(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def pdf_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def money(value: float) -> str:
    return f"{value:,.2f}"


def load_payload(path: Path) -> dict:
    data = json.loads(path.read_text())
    items = []
    subtotal = 0.0
    for raw in data["line_items"]:
        quantity = float(raw["quantity"])
        unit_price = float(raw["unit_price"])
        amount = quantity * unit_price
        subtotal += amount
        items.append(
            {
                "description": str(raw["description"]),
                "quantity": str(int(quantity) if quantity.is_integer() else quantity),
                "unit_price": money(unit_price),
                "amount": money(amount),
            }
        )
    tax_rate = float(data.get("tax_rate") or 0)
    tax = subtotal * tax_rate
    merged = {
        "quote_number": str(data["quote_number"]),
        "issue_date": str(data["issue_date"]),
        "valid_until": str(data["valid_until"]),
        "customer_legal_name": str(data["customer_legal_name"]),
        "customer_address_line1": str(data["customer_address_line1"]),
        "customer_address_line2": str(data["customer_address_line2"]),
        "customer_country": str(data["customer_country"]),
        "eu_customer": bool(data.get("eu_customer")),
        "opportunity_name": str(data["opportunity_name"]),
        "prepared_by": str(data["prepared_by"]),
        "currency": str(data["currency"]),
        "tax_label": str(data["tax_label"]),
        "subtotal": money(subtotal),
        "tax": money(tax),
        "total": money(subtotal + tax),
        "line_items": items,
    }
    return merged


def paragraph(text: str, *, bold: bool = False, size: int = 22) -> str:
    bold_xml = "<w:b/>" if bold else ""
    return (
        "<w:p>"
        "<w:r>"
        f"<w:rPr>{bold_xml}<w:sz w:val=\"{size}\"/><w:szCs w:val=\"{size}\"/></w:rPr>"
        f"<w:t xml:space=\"preserve\">{xml_escape(text)}</w:t>"
        "</w:r>"
        "</w:p>"
    )


def cell(text: str, width: int, *, bold: bool = False) -> str:
    bold_xml = "<w:b/>" if bold else ""
    return (
        f"<w:tc><w:tcPr><w:tcW w:w=\"{width}\" w:type=\"dxa\"/></w:tcPr>"
        "<w:p><w:r>"
        f"<w:rPr>{bold_xml}<w:sz w:val=\"20\"/></w:rPr>"
        f"<w:t xml:space=\"preserve\">{xml_escape(text)}</w:t>"
        "</w:r></w:p></w:tc>"
    )


def row(values: list[str], widths: list[int], *, bold: bool = False) -> str:
    cells = "".join(cell(value, width, bold=bold) for value, width in zip(values, widths))
    return f"<w:tr>{cells}</w:tr>"


def build_template_xml() -> str:
    widths = [4600, 1400, 1800, 1800]
    header = row(["Description", "Qty", "Unit price", "Amount"], widths, bold=True)
    item = row(
        ["{{description}}", "{{quantity}}", "{{unit_price}}", "{{amount}}"],
        widths,
    )
    marker_row = (
        "<w:tr><w:tc><w:tcPr><w:gridSpan w:val=\"4\"/></w:tcPr>"
        "<w:p><w:r><w:t>{marker}</w:t></w:r></w:p></w:tc></w:tr>"
    )
    table = (
        "<w:tbl>"
        "<w:tblPr><w:tblW w:w=\"9600\" w:type=\"dxa\"/>"
        "<w:tblBorders>"
        "<w:top w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"CCCCCC\"/>"
        "<w:left w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"CCCCCC\"/>"
        "<w:bottom w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"CCCCCC\"/>"
        "<w:right w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"CCCCCC\"/>"
        "<w:insideH w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"CCCCCC\"/>"
        "<w:insideV w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"CCCCCC\"/>"
        "</w:tblBorders></w:tblPr>"
        f"{header}"
        f"{marker_row.format(marker=EACH_OPEN)}"
        f"{item}"
        f"{marker_row.format(marker=EACH_CLOSE)}"
        "</w:tbl>"
    )
    parts = [
        paragraph("Service quote", bold=True, size=36),
        paragraph("{{customer_legal_name}}"),
        paragraph("Quote {{quote_number}}"),
        paragraph("Issued {{issue_date}}"),
        paragraph("Valid until {{valid_until}}"),
        paragraph("Prepared for"),
        paragraph("{{customer_address_line1}}"),
        paragraph("{{customer_address_line2}}"),
        paragraph("{{customer_country}}"),
        paragraph("Opportunity: {{opportunity_name}}"),
        paragraph("Prepared by: {{prepared_by}}"),
        paragraph("Line items", bold=True, size=24),
        table,
        paragraph("Subtotal {{currency}} {{subtotal}}"),
        paragraph("{{tax_label}} {{currency}} {{tax}}"),
        paragraph("Total {{currency}} {{total}}", bold=True),
        paragraph(
            "{{#if eu_customer}}Data protection. The customer is established in the European Union. The supplier processes personal data under the agreed data-processing terms and does not transfer personal data outside the European Union without a lawful transfer mechanism.{{/if}}"
        ),
        paragraph("Customer signature ______________________________"),
        paragraph("Name and date ______________________________"),
        paragraph(
            "Merge fields use {{name}} markers. Noca Docs maps these markers to your data when you instrument the template."
        ),
    ]
    body = "".join(parts)
    return (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<w:document xmlns:w=\"http://schemas.openxmlformats.org/wordprocessingml/2006/main\">"
        f"<w:body>{body}"
        "<w:sectPr>"
        "<w:pgSz w:w=\"11906\" w:h=\"16838\"/>"
        "<w:pgMar w:top=\"1134\" w:right=\"1134\" w:bottom=\"1134\" w:left=\"1134\"/>"
        "</w:sectPr></w:body></w:document>"
    )


def write_docx(path: Path, document_xml: str) -> None:
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>
"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""
    doc_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>
"""
    styles = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
  </w:style>
</w:styles>
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, payload in (
            ("[Content_Types].xml", content_types),
            ("_rels/.rels", rels),
            ("word/document.xml", document_xml),
            ("word/_rels/document.xml.rels", doc_rels),
            ("word/styles.xml", styles),
        ):
            archive.writestr(name, payload)


def apply_each(document_xml: str, items: list[dict]) -> str:
    start = document_xml.find(EACH_OPEN)
    end = document_xml.find(EACH_CLOSE)
    if start < 0 or end < 0 or end < start:
        raise SystemExit("Template is missing the line_items each-block.")
    open_row_start = document_xml.rfind("<w:tr>", 0, start)
    open_row_end = document_xml.find("</w:tr>", start) + len("</w:tr>")
    close_row_start = document_xml.rfind("<w:tr>", 0, end)
    close_row_end = document_xml.find("</w:tr>", end) + len("</w:tr>")
    template_row = document_xml[open_row_end:close_row_start]
    rendered = []
    for item in items:
        row_xml = template_row
        for key, value in item.items():
            row_xml = row_xml.replace("{{" + key + "}}", xml_escape(value))
        rendered.append(row_xml)
    return document_xml[:open_row_start] + "".join(rendered) + document_xml[close_row_end:]


def apply_if(document_xml: str, data: dict) -> str:
    def replace(match: re.Match) -> str:
        return match.group(2) if data.get(match.group(1)) else ""

    return IF_RE.sub(replace, document_xml)


def apply_fields(document_xml: str, data: dict) -> str:
    def replace(match: re.Match) -> str:
        key = match.group(1)
        if key not in data or isinstance(data[key], (list, dict)):
            return ""
        return xml_escape(str(data[key]))

    return FIELD_RE.sub(replace, document_xml)


def fill_template(data: dict) -> str:
    document_xml = zipfile.ZipFile(TEMPLATE).read("word/document.xml").decode()
    document_xml = apply_each(document_xml, data["line_items"])
    document_xml = apply_if(document_xml, data)
    return apply_fields(document_xml, data)


def pdf_bytes(data: dict) -> bytes:
    commands = [
        "0.102 0.227 0.361 rg",
        "0 760 595 82 re f",
        "1 1 1 rg",
        "BT /F2 11 Tf 40 808 Td (NORTHWIND LABS) Tj ET",
        "BT /F2 22 Tf 40 778 Td (Service quote) Tj ET",
        f"BT /F1 11 Tf 360 800 Td ({pdf_escape(data['quote_number'])}) Tj ET",
        f"BT /F1 10 Tf 360 784 Td ({pdf_escape('Issued ' + data['issue_date'])}) Tj ET",
        "0 0 0 rg",
        "BT /F2 11 Tf 40 724 Td (Prepared for) Tj ET",
        f"BT /F2 13 Tf 40 704 Td ({pdf_escape(data['customer_legal_name'])}) Tj ET",
        f"BT /F1 11 Tf 40 686 Td ({pdf_escape(data['customer_address_line1'])}) Tj ET",
        f"BT /F1 11 Tf 40 670 Td ({pdf_escape(data['customer_address_line2'])}) Tj ET",
        f"BT /F1 11 Tf 40 654 Td ({pdf_escape(data['customer_country'])}) Tj ET",
        f"BT /F1 11 Tf 40 628 Td ({pdf_escape('Opportunity: ' + data['opportunity_name'])}) Tj ET",
        f"BT /F1 11 Tf 40 612 Td ({pdf_escape('Prepared by: ' + data['prepared_by'])}) Tj ET",
        f"BT /F1 11 Tf 40 596 Td ({pdf_escape('Valid until ' + data['valid_until'])}) Tj ET",
        "0.102 0.227 0.361 rg",
        "40 560 515 22 re f",
        "1 1 1 rg",
        "BT /F2 10 Tf 48 567 Td (Description) Tj ET",
        "BT /F2 10 Tf 300 567 Td (Qty) Tj ET",
        "BT /F2 10 Tf 360 567 Td (Unit price) Tj ET",
        "BT /F2 10 Tf 470 567 Td (Amount) Tj ET",
    ]
    y = 538
    for index, item in enumerate(data["line_items"]):
        if index % 2 == 0:
            commands.append("0.95 0.96 0.97 rg")
            commands.append(f"40 {y - 6} 515 20 re f")
        commands.append("0 0 0 rg")
        commands.append(
            f"BT /F1 10 Tf 48 {y} Td ({pdf_escape(item['description'])}) Tj ET"
        )
        commands.append(f"BT /F1 10 Tf 300 {y} Td ({pdf_escape(item['quantity'])}) Tj ET")
        commands.append(
            f"BT /F1 10 Tf 360 {y} Td ({pdf_escape(data['currency'] + ' ' + item['unit_price'])}) Tj ET"
        )
        commands.append(
            f"BT /F1 10 Tf 470 {y} Td ({pdf_escape(data['currency'] + ' ' + item['amount'])}) Tj ET"
        )
        y -= 20
    y -= 16
    commands.extend(
        [
            f"BT /F1 11 Tf 340 {y} Td ({pdf_escape('Subtotal ' + data['currency'] + ' ' + data['subtotal'])}) Tj ET",
            f"BT /F1 11 Tf 340 {y - 16} Td ({pdf_escape(data['tax_label'] + ' ' + data['currency'] + ' ' + data['tax'])}) Tj ET",
            f"BT /F2 12 Tf 340 {y - 34} Td ({pdf_escape('Total ' + data['currency'] + ' ' + data['total'])}) Tj ET",
        ]
    )
    y -= 64
    if data["eu_customer"]:
        clause = [
            "Data protection. The customer is established in the European Union.",
            "The supplier processes personal data under the agreed data-processing terms",
            "and does not transfer personal data outside the European Union without a",
            "lawful transfer mechanism.",
        ]
        for line in clause:
            commands.append(f"BT /F1 10 Tf 40 {y} Td ({pdf_escape(line)}) Tj ET")
            y -= 14
        y -= 10
    commands.extend(
        [
            f"BT /F1 11 Tf 40 {y} Td (Customer signature ______________________________) Tj ET",
            f"BT /F1 11 Tf 40 {y - 20} Td (Name and date ______________________________) Tj ET",
            "0.4 0.4 0.4 rg",
            "BT /F1 8 Tf 40 36 Td (Sample preview rendered by this repo from the merged fields. Fictional data. Not a file downloaded from Noca.) Tj ET",
        ]
    )
    stream = "\n".join(commands).encode()
    objects = []

    def add(payload: bytes) -> int:
        objects.append(payload)
        return len(objects)

    add(b"<< /Type /Catalog /Pages 2 0 R >>")
    add(b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>")
    add(
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >>"
    )
    add(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, payload in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{number} 0 obj\n".encode())
        out.extend(payload)
        out.extend(b"\nendobj\n")
    xref = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    out.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode())
    out.extend(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(out)


def render(sample: Path) -> None:
    data = load_payload(sample)
    filled = fill_template(data)
    stem = sample.stem
    write_docx(OUTPUT / f"{stem}.docx", filled)
    pdf = pdf_bytes(data)
    (OUTPUT / f"{stem}.pdf").write_bytes(pdf)
    if stem == "harbor-analytics":
        PAGES_SAMPLES.mkdir(parents=True, exist_ok=True)
        (PAGES_SAMPLES / f"{stem}.pdf").write_bytes(pdf)
    print(f"wrote demo/output/{stem}.docx")
    print(f"wrote demo/output/{stem}.pdf")


def main() -> None:
    if "--write-template" in sys.argv:
        write_docx(TEMPLATE, build_template_xml())
        print(f"wrote {TEMPLATE.relative_to(ROOT)}")
        return
    if not TEMPLATE.exists():
        write_docx(TEMPLATE, build_template_xml())
    OUTPUT.mkdir(parents=True, exist_ok=True)
    samples = [Path(arg) for arg in sys.argv[1:] if not arg.startswith("--")]
    if not samples:
        samples = [
            ROOT / "demo" / "sample-data" / "harbor-analytics.json",
            ROOT / "demo" / "sample-data" / "northwind-us.json",
        ]
    for sample in samples:
        render(sample if sample.is_absolute() else ROOT / sample)


if __name__ == "__main__":
    main()
