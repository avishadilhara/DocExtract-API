from io import BytesIO

from PIL import Image

from docextract.app.services.image import (
    ImageExtractionError,
    extract_text_from_image,
)


class FakeOCRProvider:
    max_pages_per_document = None

    def __init__(self, text: str):
        self.text = text
        self.calls = 0

    def extract_text(self, content, *, filename, content_type):
        self.calls += 1
        return self.text


def _image_bytes() -> bytes:
    output = BytesIO()
    Image.new("RGB", (2, 2), "white").save(output, format="PNG")
    return output.getvalue()


def test_extract_text_from_image_uses_provider_and_returns_text():
    provider = FakeOCRProvider("  receipt text  ")

    text = extract_text_from_image(
        _image_bytes(),
        filename="receipt.png",
        content_type="image/png",
        ocr_provider=provider,
    )

    assert text == "receipt text"
    assert provider.calls == 1


def test_extract_text_from_image_rejects_invalid_image():
    provider = FakeOCRProvider("unused")

    try:
        extract_text_from_image(
            b"not an image",
            filename="receipt.png",
            content_type="image/png",
            ocr_provider=provider,
        )
    except ImageExtractionError as exc:
        assert "valid image" in str(exc)
    else:
        raise AssertionError("Expected ImageExtractionError")


def test_extract_text_from_image_rejects_empty_ocr_result():
    provider = FakeOCRProvider("  ")

    try:
        extract_text_from_image(
            _image_bytes(),
            filename="receipt.png",
            content_type="image/png",
            ocr_provider=provider,
        )
    except ImageExtractionError as exc:
        assert "No readable text" in str(exc)
    else:
        raise AssertionError("Expected ImageExtractionError")
