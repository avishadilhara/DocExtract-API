from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from docextract.app.schemas.cv import CV
from docextract.app.schemas.extraction import ExtractResponse
from docextract.app.schemas.invoice import Invoice
from docextract.app.schemas.receipt import Receipt


def test_invoice_accepts_valid_data():
    invoice = Invoice(
        invoice_number="INV-001",
        vendor_name="Example Ltd",
        issue_date=date(2026, 12, 1),
        total=Decimal("125.50"),
        currency="USD",
    )

    assert invoice.total == Decimal("125.50")


def test_invoice_requires_invoice_number():
    with pytest.raises(ValidationError):
        Invoice(
            vendor_name="Example Ltd",
            issue_date=date(2026, 12, 1),
            total=Decimal("125.50"),
            currency="USD",
        )


def test_invoice_rejects_non_numeric_total():
    with pytest.raises(ValidationError):
        Invoice(
            invoice_number="INV-001",
            vendor_name="Example Ltd",
            issue_date=date(2026, 12, 1),
            total="not a number",
            currency="USD",
        )



def test_receipt_accepts_valid_data():
    receipt = Receipt(
        merchant_name="Corner Shop",
        transaction_date=date(2026, 12, 1),
        total=Decimal("12.50"),
        currency="USD",
    )

    assert receipt.total == Decimal("12.50")


def test_receipt_requires_merchant_name():
    with pytest.raises(ValidationError):
        Receipt(
            transaction_date=date(2026, 12, 1),
            total=Decimal("12.50"),
            currency="USD",
        )


def test_receipt_rejects_non_numeric_total():
    with pytest.raises(ValidationError):
        Receipt(
            merchant_name="Corner Shop",
            transaction_date=date(2026, 12, 1),
            total="not money",
            currency="USD",
        )


def test_cv_accepts_valid_data():
    cv = CV(
        full_name="Alex Example",
        email="alex@example.com",
        skills=["Python", "FastAPI"],
    )

    assert cv.skills == ["Python", "FastAPI"]


def test_cv_email_is_optional():
    cv = CV(full_name="Alex Example", skills=[])

    assert cv.email is None


def test_cv_requires_full_name():
    with pytest.raises(ValidationError):
        CV(skills=["Python"])


def test_cv_rejects_skills_as_a_string():
    with pytest.raises(ValidationError):
        CV(full_name="Alex Example", skills="Python")


def test_extract_response_accepts_data_and_metadata():
    response = ExtractResponse(
        data={"invoice_number": "INV-001"},
        meta={"provider": "groq", "latency_ms": 840, "retries": 0},
    )

    assert response.meta.provider == "groq"

