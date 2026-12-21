from os import PathLike

import pymupdf as fitz

from docextract.app.ocr.base import OCRInputTooLargeError, OCRProvider
from docextract.app.ocr.tesseract_provider import TesseractProvider


class PDFExtractionError(Exception):
    pass


def _ocr_page(page: fitz.Page, ocr_provider: OCRProvider) -> str:
    pixmap = page.get_pixmap(matrix=fitz.Matrix(300 / 72, 300 / 72))
    return ocr_provider.extract_text(
        pixmap.tobytes("png"),
        filename="page.png",
        content_type="image/png",
    )


def extract_text_from_pdf(
    source: bytes | str | PathLike[str],
    *,
    ocr_scanned_pages: bool = True,
    ocr_provider: OCRProvider | None = None,
) -> str:
    selected_ocr_provider = (
        ocr_provider if ocr_provider is not None else TesseractProvider()
    )
    try:
        document = (
            fitz.open(stream=source, filetype="pdf")
            if isinstance(source, bytes)
            else fitz.open(source)
        )
        with document:
            text_parts: list[str] = []
            ocr_page_count = 0
            for page in document:
                page_text = page.get_text("text").strip()

                if page_text:
                    text_parts.append(page_text)
                elif ocr_scanned_pages:
                    ocr_page_count += 1
                    max_ocr_pages = selected_ocr_provider.max_pages_per_document
                    if max_ocr_pages and ocr_page_count > max_ocr_pages:
                        page_label = "page" if max_ocr_pages == 1 else "pages"
                        raise OCRInputTooLargeError(
                            f"OCR provider supports at most {max_ocr_pages} "
                            f"scanned {page_label} per PDF."
                        )
                    text_parts.append(
                        _ocr_page(page, selected_ocr_provider).strip()
                    )

            text = "\n\n".join(part for part in text_parts if part).strip()
    except (fitz.FileDataError, RuntimeError) as exc:
        raise PDFExtractionError("The uploaded file is not a valid PDF.") from exc
    if not text:
        raise PDFExtractionError(
            "No readable text was found in the PDF."
            if not ocr_scanned_pages
            else "No readable text was found in the PDF or by OCR."
        )

    return text
