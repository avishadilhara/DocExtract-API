from io import BytesIO

import httpx
import pytesseract
import pytest
from PIL import Image

from docextract.app.config import Settings
from docextract.app.ocr.base import OCRInputTooLargeError, OCRProviderError
from docextract.app.ocr.factory import create_ocr_provider
from docextract.app.ocr.ocr_space_provider import OCRSpaceProvider
from docextract.app.ocr.tesseract_provider import TesseractProvider


def _image_bytes() -> bytes:
    output = BytesIO()
    Image.new("RGB", (2, 2), "white").save(output, format="PNG")
    return output.getvalue()


def _response(payload: dict) -> httpx.Response:
    return httpx.Response(
        200,
        json=payload,
        request=httpx.Request("POST", "https://api.ocr.space/parse/image"),
    )


def test_ocr_space_provider_sends_authenticated_multipart_request(monkeypatch):
    observed = {}

    def fake_post(url, **kwargs):
        observed["url"] = url
        observed.update(kwargs)
        return _response(
            {
                "IsErroredOnProcessing": False,
                "ParsedResults": [{"ParsedText": "Invoice text\n"}],
            }
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    provider = OCRSpaceProvider("secret", engine=3)

    result = provider.extract_text(
        _image_bytes(),
        filename="invoice.png",
        content_type="image/png",
    )

    assert result == "Invoice text"
    assert observed["headers"] == {"apikey": "secret"}
    assert observed["data"] == {"OCREngine": "3"}
    assert observed["files"]["file"][0] == "invoice.png"
    assert observed["files"]["file"][2] == "image/png"
    assert observed["timeout"] == 30


def test_ocr_space_provider_rejects_missing_key_before_network_call(monkeypatch):
    def fail_if_called(*args, **kwargs):
        raise AssertionError("OCR.space must not be called without a key")

    monkeypatch.setattr(httpx, "post", fail_if_called)

    with pytest.raises(OCRProviderError, match="not configured"):
        OCRSpaceProvider(None).extract_text(
            _image_bytes(),
            filename="scan.png",
            content_type="image/png",
        )


def test_ocr_space_provider_maps_provider_errors(monkeypatch):
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: _response(
            {"IsErroredOnProcessing": True, "ErrorMessage": ["quota"]}
        ),
    )

    with pytest.raises(OCRProviderError, match="check the provider quota"):
        OCRSpaceProvider("secret").extract_text(
            _image_bytes(),
            filename="scan.png",
            content_type="image/png",
        )


def test_ocr_space_provider_maps_timeouts(monkeypatch):
    def timeout(*args, **kwargs):
        raise httpx.TimeoutException("private transport detail")

    monkeypatch.setattr(httpx, "post", timeout)

    with pytest.raises(OCRProviderError, match="timed out"):
        OCRSpaceProvider("secret").extract_text(
            _image_bytes(),
            filename="scan.png",
            content_type="image/png",
        )


def test_ocr_space_provider_maps_http_failures(monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.HTTPStatusError(
            "private response",
            request=httpx.Request("POST", "https://api.ocr.space/parse/image"),
            response=httpx.Response(429),
        )

    monkeypatch.setattr(httpx, "post", fail)

    with pytest.raises(OCRProviderError, match="request failed"):
        OCRSpaceProvider("secret").extract_text(
            _image_bytes(),
            filename="scan.png",
            content_type="image/png",
        )


def test_ocr_space_provider_rejects_malformed_response(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: _response([]))

    with pytest.raises(OCRProviderError, match="invalid response"):
        OCRSpaceProvider("secret").extract_text(
            _image_bytes(),
            filename="scan.png",
            content_type="image/png",
        )


def test_ocr_space_provider_handles_empty_recognition(monkeypatch):
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: _response(
            {"IsErroredOnProcessing": False, "ParsedResults": [{"ParsedText": ""}]}
        ),
    )

    assert (
        OCRSpaceProvider("secret").extract_text(
            _image_bytes(),
            filename="blank.png",
            content_type="image/png",
        )
        == ""
    )


def test_ocr_space_provider_rejects_files_over_free_tier_limit():
    with pytest.raises(OCRInputTooLargeError, match="up to 1 MB"):
        OCRSpaceProvider("secret").extract_text(
            b"x" * 1_000_001,
            filename="large.png",
            content_type="image/png",
        )


def test_ocr_space_provider_rejects_unsupported_engine():
    with pytest.raises(ValueError, match="engine must be 2 or 3"):
        OCRSpaceProvider("secret", engine=1)


def test_provider_factory_selects_ocr_space_from_settings():
    provider = create_ocr_provider(
        Settings(ocr_provider="ocr_space", ocr_space_api_key="test-key")
    )

    assert isinstance(provider, OCRSpaceProvider)
    assert provider.api_key == "test-key"


def test_provider_factory_preserves_local_tesseract_default():
    assert isinstance(
        create_ocr_provider(Settings(_env_file=None)),
        TesseractProvider,
    )


def test_tesseract_provider_returns_recognized_text(monkeypatch):
    monkeypatch.setattr(pytesseract, "image_to_string", lambda image: " OCR text ")

    result = TesseractProvider().extract_text(
        _image_bytes(),
        filename="scan.png",
        content_type="image/png",
    )

    assert result == "OCR text"


def test_tesseract_provider_reports_missing_binary(monkeypatch):
    def missing_tesseract(image):
        raise pytesseract.TesseractNotFoundError()

    monkeypatch.setattr(pytesseract, "image_to_string", missing_tesseract)

    with pytest.raises(OCRProviderError, match="not installed"):
        TesseractProvider().extract_text(
            _image_bytes(),
            filename="scan.png",
            content_type="image/png",
        )


def test_tesseract_provider_reports_processing_errors(monkeypatch):
    def failed_tesseract(image):
        raise pytesseract.TesseractError(1, "private output")

    monkeypatch.setattr(pytesseract, "image_to_string", failed_tesseract)

    with pytest.raises(OCRProviderError, match="could not process"):
        TesseractProvider().extract_text(
            _image_bytes(),
            filename="scan.png",
            content_type="image/png",
        )
