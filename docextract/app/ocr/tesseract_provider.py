from io import BytesIO

import pytesseract
from PIL import Image

from docextract.app.ocr.base import OCRProviderError


class TesseractProvider:
    max_pages_per_document = None

    def extract_text(
        self,
        content: bytes,
        *,
        filename: str,
        content_type: str,
    ) -> str:
        del filename, content_type
        try:
            image = Image.open(BytesIO(content))
            return pytesseract.image_to_string(image).strip()
        except pytesseract.TesseractNotFoundError as exc:
            raise OCRProviderError("Tesseract is not installed.") from exc
        except pytesseract.TesseractError as exc:
            raise OCRProviderError("Tesseract could not process the document.") from exc
