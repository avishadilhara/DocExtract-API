from io import BytesIO

from PIL import Image, UnidentifiedImageError

from docextract.app.ocr.base import OCRProvider


class ImageExtractionError(Exception):
    pass


def extract_text_from_image(
    source: bytes,
    *,
    filename: str,
    content_type: str,
    ocr_provider: OCRProvider,
) -> str:
    try:
        with Image.open(BytesIO(source)) as image:
            image.verify()
    except (Image.DecompressionBombError, OSError, UnidentifiedImageError) as exc:
        raise ImageExtractionError("The uploaded file is not a valid image.") from exc

    text = ocr_provider.extract_text(
        source,
        filename=filename,
        content_type=content_type,
    ).strip()
    if not text:
        raise ImageExtractionError("No readable text was found in the image.")
    return text
