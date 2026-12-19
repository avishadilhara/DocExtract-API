from io import BytesIO
from os import PathLike

import pymupdf as fitz
import pytesseract
from PIL import Image


class PDFExtractionError(Exception):
    pass


def _ocr_page(page: fitz.Page) -> str:
    pixmap = page.get_pixmap(matrix=fitz.Matrix(300 / 72, 300 / 72))
    image = Image.open(BytesIO(pixmap.tobytes("png")))
    return pytesseract.image_to_string(image)


def extract_text_from_pdf(
    source: bytes | str | PathLike[str],
    *,
    ocr_scanned_pages: bool = True,
) -> str:
    try:
        document = (
            fitz.open(stream=source, filetype="pdf")
            if isinstance(source, bytes)
            else fitz.open(source)
        )
        with document:
            text_parts: list[str] = []
            for page in document:
                page_text = page.get_text("text").strip()

                if page_text:
                    text_parts.append(page_text)
                elif ocr_scanned_pages:
                    text_parts.append(_ocr_page(page).strip())

            text = "\n\n".join(part for part in text_parts if part).strip()
    except (fitz.FileDataError, RuntimeError) as exc:
        raise PDFExtractionError("The uploaded file is not a valid PDF.") from exc
    except pytesseract.TesseractNotFoundError as exc:
        raise PDFExtractionError(
            "The PDF appears to be scanned, but OCR is unavailable."
        ) from exc

    if not text:
        raise PDFExtractionError(
            "No readable text was found in the PDF."
            if not ocr_scanned_pages
            else "No readable text was found in the PDF or by OCR."
        )

    return text
