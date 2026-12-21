import pymupdf as fitz

from docextract.app.ocr.base import OCRInputTooLargeError, OCRProviderError
from docextract.app.ocr.ocr_space_provider import OCRSpaceProvider
from docextract.app.services.pdf import (
    PDFExtractionError,
    extract_text_from_pdf,
)


class FakeOCRProvider:
    def __init__(self, text: str, max_pages_per_document: int | None = None):
        self.text = text
        self.max_pages_per_document = max_pages_per_document
        self.calls = []

    def extract_text(self, content, *, filename, content_type):
        self.calls.append((content, filename, content_type))
        return self.text


def test_extract_text_from_text_pdf():
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Invoice INV-001")

    pdf_bytes = document.tobytes()
    document.close()

    assert extract_text_from_pdf(pdf_bytes) == "Invoice INV-001"


def test_text_pdf_does_not_require_ocr_provider_credentials():
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Digital invoice")
    pdf_bytes = document.tobytes()
    document.close()

    assert extract_text_from_pdf(
        pdf_bytes,
        ocr_provider=OCRSpaceProvider(None),
    ) == "Digital invoice"


def test_extract_text_rejects_invalid_pdf():
    try:
        extract_text_from_pdf(b"not a PDF")
    except PDFExtractionError as exc:
        assert "valid PDF" in str(exc)
    else:
        raise AssertionError("Expected PDFExtractionError")


def test_extract_text_falls_back_to_ocr():
    document = fitz.open()
    document.new_page()
    pdf_bytes = document.tobytes()
    document.close()
    provider = FakeOCRProvider("Scanned invoice text")

    assert extract_text_from_pdf(pdf_bytes, ocr_provider=provider) == (
        "Scanned invoice text"
    )
    assert len(provider.calls) == 1
    assert provider.calls[0][1:] == ("page.png", "image/png")


def test_extract_text_preserves_text_pages_and_uses_ocr_for_scanned_pages():
    document = fitz.open()
    text_page = document.new_page()
    text_page.insert_text((72, 72), "Digital page")
    document.new_page()
    pdf_bytes = document.tobytes()
    document.close()
    provider = FakeOCRProvider("Scanned page")

    assert extract_text_from_pdf(pdf_bytes, ocr_provider=provider) == (
        "Digital page\n\nScanned page"
    )
    assert len(provider.calls) == 1


def test_extract_text_propagates_ocr_provider_errors():
    document = fitz.open()
    document.new_page()
    pdf_bytes = document.tobytes()
    document.close()

    class FailedOCRProvider:
        max_pages_per_document = None

        def extract_text(self, content, *, filename, content_type):
            raise OCRProviderError("unavailable")

    try:
        extract_text_from_pdf(pdf_bytes, ocr_provider=FailedOCRProvider())
    except OCRProviderError:
        pass
    else:
        raise AssertionError("Expected OCRProviderError")


def test_extract_text_limits_scanned_pages_when_provider_sets_a_cap():
    document = fitz.open()
    document.new_page()
    document.new_page()
    pdf_bytes = document.tobytes()
    document.close()
    provider = FakeOCRProvider("Scanned page", max_pages_per_document=1)

    try:
        extract_text_from_pdf(pdf_bytes, ocr_provider=provider)
    except OCRInputTooLargeError as exc:
        assert "at most 1 scanned page" in str(exc)
    else:
        raise AssertionError("Expected OCRInputTooLargeError")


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
