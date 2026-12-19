import pymupdf as fitz

import docextract.app.services.pdf as pdf_service
from docextract.app.services.pdf import (
    PDFExtractionError,
    extract_text_from_pdf,
)


def test_extract_text_from_text_pdf():
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Invoice INV-001")

    pdf_bytes = document.tobytes()
    document.close()

    assert extract_text_from_pdf(pdf_bytes) == "Invoice INV-001"


def test_extract_text_rejects_invalid_pdf():
    try:
        extract_text_from_pdf(b"not a PDF")
    except PDFExtractionError as exc:
        assert "valid PDF" in str(exc)
    else:
        raise AssertionError("Expected PDFExtractionError")


def test_extract_text_falls_back_to_ocr(monkeypatch):
    document = fitz.open()
    document.new_page()
    pdf_bytes = document.tobytes()
    document.close()

    monkeypatch.setattr(pdf_service, "_ocr_page", lambda page: "Scanned invoice text")

    assert extract_text_from_pdf(pdf_bytes) == "Scanned invoice text"


def test_extract_text_rejects_empty_pdf_when_ocr_disabled():
    document = fitz.open()
    document.new_page()
    pdf_bytes = document.tobytes()
    document.close()

    try:
        extract_text_from_pdf(pdf_bytes, ocr_scanned_pages=False)
    except PDFExtractionError as exc:
        assert "No readable text was found in the PDF." in str(exc)
    else:
        raise AssertionError("Expected PDFExtractionError")
