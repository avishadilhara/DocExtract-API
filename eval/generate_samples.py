import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Literal

import pymupdf as fitz
from pydantic import BaseModel

from docextract.app.schemas.cv import CV
from docextract.app.schemas.invoice import Invoice
from docextract.app.schemas.receipt import Receipt
from docextract.app.services.pdf import extract_text_from_pdf

SchemaName = Literal["invoice", "receipt", "cv"]


@dataclass(frozen=True)
class Sample:
    sample_id: str
    schema: SchemaName
    language: Literal["en", "si"]
    fields: dict[str, object]
    layout: int


ROOT = Path(__file__).resolve().parent
SAMPLES_DIR = ROOT / "samples"
LABELS_DIR = ROOT / "labels"
MODELS: dict[SchemaName, type[BaseModel]] = {
    "invoice": Invoice,
    "receipt": Receipt,
    "cv": CV,
}

SAMPLES = (
    Sample(
        "invoice-001",
        "invoice",
        "en",
        {
            "invoice_number": "INV-DEMO-001",
            "vendor_name": "Cedar Finch Studio",
            "issue_date": "2025-01-12",
            "total": "1250.00",
            "currency": "USD",
        },
        0,
    ),
    Sample(
        "invoice-002",
        "invoice",
        "en",
        {
            "invoice_number": "INV-DEMO-002",
            "vendor_name": "Northstar Bicycle Repair",
            "issue_date": "2025-02-20",
            "total": "86.50",
            "currency": "USD",
        },
        1,
    ),
    Sample(
        "invoice-003",
        "invoice",
        "en",
        {
            "invoice_number": "INV-DEMO-003",
            "vendor_name": "Blue Lantern Printing",
            "issue_date": "2025-03-05",
            "total": "243.75",
            "currency": "USD",
        },
        2,
    ),
    Sample(
        "invoice-004",
        "invoice",
        "en",
        {
            "invoice_number": "INV-DEMO-004",
            "vendor_name": "Copper Kettle Catering",
            "issue_date": "2025-04-18",
            "total": "510.00",
            "currency": "USD",
        },
        3,
    ),
    Sample(
        "invoice-005",
        "invoice",
        "en",
        {
            "invoice_number": "INV-DEMO-005",
            "vendor_name": "Pebble Pine Gardens",
            "issue_date": "2025-05-07",
            "total": "72.40",
            "currency": "USD",
        },
        0,
    ),
    Sample(
        "invoice-006",
        "invoice",
        "en",
        {
            "invoice_number": "INV-DEMO-006",
            "vendor_name": "Juniper Cloud Services",
            "issue_date": "2025-06-30",
            "total": "199.99",
            "currency": "USD",
        },
        1,
    ),
    Sample(
        "invoice-007",
        "invoice",
        "en",
        {
            "invoice_number": "INV-DEMO-007",
            "vendor_name": "Mango Grove Traders",
            "issue_date": "2025-07-14",
            "total": "12500.00",
            "currency": "LKR",
        },
        2,
    ),
    Sample(
        "invoice-008",
        "invoice",
        "si",
        {
            "invoice_number": "INV-SI-008",
            "vendor_name": "හිරු මුද්‍රණාලය",
            "issue_date": "2025-08-21",
            "total": "7350.00",
            "currency": "LKR",
        },
        0,
    ),
    Sample(
        "receipt-001",
        "receipt",
        "en",
        {
            "merchant_name": "Willow Corner Market",
            "transaction_date": "2025-01-16",
            "total": "18.42",
            "currency": "USD",
        },
        0,
    ),
    Sample(
        "receipt-002",
        "receipt",
        "en",
        {
            "merchant_name": "Copper Kettle Cafe",
            "transaction_date": "2025-02-02",
            "total": "24.00",
            "currency": "USD",
        },
        1,
    ),
    Sample(
        "receipt-003",
        "receipt",
        "en",
        {
            "merchant_name": "Bluebird Book Nook",
            "transaction_date": "2025-03-11",
            "total": "39.95",
            "currency": "USD",
        },
        2,
    ),
    Sample(
        "receipt-004",
        "receipt",
        "en",
        {
            "merchant_name": "Harborlight Pharmacy",
            "transaction_date": "2025-04-09",
            "total": "12.70",
            "currency": "USD",
        },
        3,
    ),
    Sample(
        "receipt-005",
        "receipt",
        "en",
        {
            "merchant_name": "Cloudberry Fruit Stand",
            "transaction_date": "2025-05-23",
            "total": "7.25",
            "currency": "USD",
        },
        0,
    ),
    Sample(
        "receipt-006",
        "receipt",
        "en",
        {
            "merchant_name": "Stationery Square",
            "transaction_date": "2025-06-14",
            "total": "16.80",
            "currency": "USD",
        },
        1,
    ),
    Sample(
        "receipt-007",
        "receipt",
        "en",
        {
            "merchant_name": "Cinnamon Cart",
            "transaction_date": "2025-07-30",
            "total": "950.00",
            "currency": "LKR",
        },
        2,
    ),
    Sample(
        "receipt-008",
        "receipt",
        "si",
        {
            "merchant_name": "මල් පෙති වෙළඳසැල",
            "transaction_date": "2025-08-17",
            "total": "1840.00",
            "currency": "LKR",
        },
        0,
    ),
    Sample(
        "cv-001",
        "cv",
        "en",
        {
            "full_name": "Maya Ellery",
            "email": "maya.ellery@example.com",
            "skills": ["Python", "SQL", "Data analysis"],
        },
        0,
    ),
    Sample(
        "cv-002",
        "cv",
        "en",
        {
            "full_name": "Rowan Vale",
            "email": "rowan.vale@example.com",
            "skills": ["Project coordination", "Excel", "Documentation"],
        },
        1,
    ),
    Sample(
        "cv-003",
        "cv",
        "en",
        {
            "full_name": "Tara Solis",
            "email": "tara.solis@example.com",
            "skills": ["JavaScript", "Accessibility", "CSS"],
        },
        2,
    ),
    Sample(
        "cv-004",
        "cv",
        "en",
        {
            "full_name": "Arin Wells",
            "email": None,
            "skills": ["Inventory planning", "Customer service", "Scheduling"],
        },
        3,
    ),
    Sample(
        "cv-005",
        "cv",
        "en",
        {
            "full_name": "Samir Perera",
            "email": "samir.perera@example.com",
            "skills": ["Python", "API testing", "Git"],
        },
        0,
    ),
    Sample(
        "cv-006",
        "cv",
        "en",
        {
            "full_name": "Mira Quill",
            "email": "mira.quill@example.com",
            "skills": ["Writing", "Research", "Editing"],
        },
        1,
    ),
    Sample(
        "cv-007",
        "cv",
        "en",
        {
            "full_name": "Nalin Jayasena",
            "email": "nalin.jayasena@example.com",
            "skills": ["Bookkeeping", "Excel", "Reporting"],
        },
        2,
    ),
    Sample(
        "cv-008",
        "cv",
        "si",
        {
            "full_name": "නිමාලි පෙරේරා",
            "email": "nimali.perera@example.com",
            "skills": ["Python", "SQL", "දත්ත විශ්ලේෂණය"],
        },
        0,
    ),
)


def _format_money(fields: dict[str, object]) -> str:
    amount = Decimal(str(fields["total"]))
    currency = str(fields["currency"])
    return f"{currency} {amount:,.2f}"


def _render_invoice(sample: Sample) -> str:
    fields = sample.fields
    invoice_number = str(fields["invoice_number"])
    vendor_name = str(fields["vendor_name"])
    issue_date = str(fields["issue_date"])
    total = _format_money(fields)

    if sample.language == "si":
        return (
            "ඉන්වොයිසිය\n"
            f"ඉන්වොයිස් අංකය: {invoice_number}\n"
            f"විකුණුම්කරු: {vendor_name}\n"
            f"දිනය: {issue_date}\n"
            f"මුළු මුදල: {total}"
        )

    layouts = (
        (
            "INVOICE",
            f"Invoice number: {invoice_number}",
            f"Vendor: {vendor_name}",
            f"Issue date: {issue_date}",
            f"Total due: {total}",
        ),
        (
            "TAX INVOICE",
            f"Supplier: {vendor_name}",
            f"Reference: {invoice_number}",
            f"Date issued: {issue_date}",
            f"Balance payable: {total}",
        ),
        (
            "Invoice",
            f"No. {invoice_number}",
            f"From: {vendor_name}",
            f"Date: {issue_date}",
            f"Please remit {total}",
        ),
        (
            "STATEMENT OF CHARGES",
            f"Issued by: {vendor_name}",
            f"Invoice ID: {invoice_number}",
            f"Created: {issue_date}",
            f"Amount payable: {total}",
        ),
    )
    return "\n".join(layouts[sample.layout])


def _render_receipt(sample: Sample) -> str:
    fields = sample.fields
    merchant_name = str(fields["merchant_name"])
    transaction_date = str(fields["transaction_date"])
    total = _format_money(fields)

    if sample.language == "si":
        return (
            "විකුණුම් රිසිට්පත\n"
            f"වෙළඳසැල: {merchant_name}\n"
            f"දිනය: {transaction_date}\n"
            f"ගෙවූ මුළු මුදල: {total}"
        )

    layouts = (
        (
            "SALES RECEIPT",
            f"Merchant: {merchant_name}",
            f"Date: {transaction_date}",
            f"Total paid: {total}",
        ),
        (
            "PURCHASE SUMMARY",
            f"Store name: {merchant_name}",
            f"Transaction date: {transaction_date}",
            f"Amount charged: {total}",
        ),
        (
            "Customer copy",
            merchant_name,
            f"Purchased on {transaction_date}",
            f"Grand total {total}",
        ),
        (
            "RECEIPT",
            f"Sold by: {merchant_name}",
            f"Sale date: {transaction_date}",
            f"Paid in full: {total}",
        ),
    )
    return "\n".join(layouts[sample.layout])


def _render_cv(sample: Sample) -> str:
    fields = sample.fields
    full_name = str(fields["full_name"])
    email = fields["email"]
    skills = ", ".join(str(skill) for skill in fields["skills"])

    if sample.language == "si":
        return (
            "ජීව දත්ත පත්‍රය\n"
            f"නම: {full_name}\n"
            f"විද්‍යුත් තැපෑල: {email}\n"
            f"කුසලතා: {skills}"
        )

    contact_line = f"Email: {email}" if email else "Contact details available on request"
    layouts = (
        (
            "CURRICULUM VITAE",
            f"Name: {full_name}",
            contact_line,
            f"Skills: {skills}",
        ),
        (
            "PROFILE",
            full_name,
            f"Contact: {email or 'Not provided'}",
            f"Core competencies: {skills}",
        ),
        (
            "RESUME",
            f"Candidate: {full_name}",
            contact_line,
            "Technical and professional skills",
            skills,
        ),
        (
            "PROFESSIONAL SUMMARY",
            full_name,
            f"Reach me at: {email or 'Not provided'}",
            f"Areas of strength: {skills}",
        ),
    )
    return "\n".join(layouts[sample.layout])


def _render_text(sample: Sample) -> str:
    renderers = {
        "invoice": _render_invoice,
        "receipt": _render_receipt,
        "cv": _render_cv,
    }
    return renderers[sample.schema](sample)


def _render_pdf(text: str) -> bytes:
    lines = text.splitlines()
    document = fitz.open()
    page = document.new_page(width=595, height=842)
    page.insert_text((54, 78), lines[0], fontname="hebo", fontsize=18)
    remaining = page.insert_textbox(
        fitz.Rect(54, 104, 541, 788),
        "\n".join(lines[1:]),
        fontname="helv",
        fontsize=11,
        lineheight=1.5,
    )
    if remaining < 0:
        raise ValueError("Generated sample content does not fit on one page.")

    pdf_bytes = document.tobytes()
    document.close()
    return pdf_bytes


def _normalize_text(text: str) -> str:
    return " ".join(text.split())


def generate_samples() -> int:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    LABELS_DIR.mkdir(parents=True, exist_ok=True)

    for sample in SAMPLES:
        model = MODELS[sample.schema]
        expected = model.model_validate(sample.fields).model_dump(mode="json")
        document_text = _render_text(sample)
        input_file = f"{sample.sample_id}.txt" if sample.language == "si" else f"{sample.sample_id}.pdf"
        sample_path = SAMPLES_DIR / input_file
        if sample.language == "si":
            sample_path.write_text(document_text + "\n", encoding="utf-8")
        else:
            pdf_bytes = _render_pdf(document_text)
            extracted_text = extract_text_from_pdf(
                pdf_bytes,
                ocr_scanned_pages=False,
            )
            if _normalize_text(extracted_text) != _normalize_text(document_text):
                raise ValueError(
                    f"Text extraction did not round-trip for {sample.sample_id}"
                )
            sample_path.write_bytes(pdf_bytes)

        label = {
            "schema": sample.schema,
            "language": sample.language,
            "input_file": input_file,
            "expected": expected,
        }
        (LABELS_DIR / f"{sample.sample_id}.json").write_text(
            json.dumps(label, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    return len(SAMPLES)


if __name__ == "__main__":
    count = generate_samples()
    print(f"Generated {count} synthetic documents and JSON labels.")
