from docextract.app.config import Settings
from docextract.app.ocr.base import OCRProvider
from docextract.app.ocr.ocr_space_provider import OCRSpaceProvider
from docextract.app.ocr.tesseract_provider import TesseractProvider


def create_ocr_provider(settings: Settings) -> OCRProvider:
    if settings.ocr_provider == "ocr_space":
        api_key = (
            settings.ocr_space_api_key.get_secret_value()
            if settings.ocr_space_api_key
            else None
        )
        return OCRSpaceProvider(api_key, engine=settings.ocr_space_engine)
    return TesseractProvider()
