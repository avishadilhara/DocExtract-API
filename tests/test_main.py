import io
import json
import logging
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from docextract.app.api import routes
from docextract.app.api.dependencies import get_settings
from docextract.app.api.routes import get_extractor
from docextract.app.config import Settings
from docextract.app.main import api_app, app, create_api_app, request_logger
from docextract.app.middleware import (
    JsonLogFormatter,
    RequestBodyLimitMiddleware,
)
from docextract.app.rate_limit import InMemoryRateLimiter
from docextract.app.services.extractor import Extractor

TEST_API_KEY = "test-api-key"
client = TestClient(app, headers={"x-api-key": TEST_API_KEY})


@pytest.fixture(autouse=True)
def configure_test_app(monkeypatch):
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_settings,
        lambda: Settings(api_key=TEST_API_KEY),
    )
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_extractor,
        lambda: Extractor(FakeProvider([VALID_INVOICE_JSON])),
    )
    monkeypatch.setattr(
        api_app.state,
        "rate_limiter",
        InMemoryRateLimiter(),
        raising=False,
    )


class FakeProvider:
    name = "fake"

    def __init__(self, outputs: list[str]):
        self.outputs = outputs
        self.calls = 0

    def generate(self, prompt: str) -> str:
        output = self.outputs[self.calls]
        self.calls += 1
        return output


VALID_INVOICE_JSON = (
    '{"invoice_number":"INV-001","vendor_name":"Example Ltd",'
    '"issue_date":"2026-12-01","total":"125.50","currency":"USD"}'
)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_root_returns_json_for_api_clients_and_html_for_browsers():
    api_response = client.get("/", headers={"Accept": "application/json"})
    assert api_response.status_code == 200
    assert api_response.json()["status"] == "healthy"

    browser_response = client.get("/", headers={"Accept": "text/html"})
    assert browser_response.status_code == 200
    assert "text/html" in browser_response.headers["content-type"]
    assert "DocExtract API" in browser_response.text
    assert "https://avidev-labs.vercel.app/projects/docextract-api" in browser_response.text


def test_health_returns_html_for_browsers():
    response = client.get("/health", headers={"Accept": "text/html"})
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "All systems operational" in response.text


def test_browser_get_on_post_only_route_returns_405_html():
    browser_response = client.get("/demo/extract", headers={"Accept": "text/html"})
    assert browser_response.status_code == 405
    assert "text/html" in browser_response.headers["content-type"]
    assert "POST Only" in browser_response.text

    api_response = client.get("/demo/extract", headers={"Accept": "application/json"})
    assert api_response.status_code == 405
    assert api_response.json() == {"detail": "Method Not Allowed"}


def test_browser_unknown_route_returns_404_html():
    browser_response = client.get("/does-not-exist", headers={"Accept": "text/html"})
    assert browser_response.status_code == 404
    assert "text/html" in browser_response.headers["content-type"]
    assert "Page not found" in browser_response.text


def test_demo_extract_requires_api_key():
    anonymous_client = TestClient(app)
    missing = anonymous_client.post(
        "/demo/extract",
        json={"schema": "invoice", "sample_id": "invoice-001"},
    )
    invalid = anonymous_client.post(
        "/demo/extract",
        headers={"X-API-Key": "wrong-key"},
        json={"schema": "invoice", "sample_id": "invoice-001"},
    )

    assert missing.status_code == 401
    assert invalid.status_code == 401


def test_demo_extract_uses_only_preset_sample_and_returns_remaining_header():
    response = client.post(
        "/demo/extract",
        json={"schema": "invoice", "sample_id": "invoice-001"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["invoice_number"] == "INV-001"
    assert response.headers["x-demo-remaining"] == "2"


def test_demo_extract_rejects_unknown_or_mismatched_sample():
    response = client.post(
        "/demo/extract",
        json={"schema": "receipt", "sample_id": "invoice-001"},
    )

    assert response.status_code == 422
    assert response.json()["error"] == "validation_failed"
    assert response.headers["x-demo-remaining"] == "2"


def test_demo_extract_is_rate_limited_per_client(monkeypatch):
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_settings,
        lambda: Settings(
            api_key=TEST_API_KEY,
            demo_rate_limit_requests=1,
            demo_rate_limit_window_seconds=60,
        ),
    )
    payload = {"schema": "invoice", "sample_id": "invoice-001"}

    first = client.post("/demo/extract", json=payload)
    repeated = client.post("/demo/extract", json=payload)

    assert first.status_code == 200
    assert first.headers["x-demo-remaining"] == "0"
    assert repeated.status_code == 429
    assert repeated.headers["x-demo-remaining"] == "0"
    assert int(repeated.headers["retry-after"]) > 0


def test_demo_extract_rate_limits_by_forwarded_client_ip(monkeypatch):
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_settings,
        lambda: Settings(
            api_key=TEST_API_KEY,
            demo_rate_limit_requests=1,
            demo_rate_limit_window_seconds=60,
        ),
    )
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_extractor,
        lambda: Extractor(FakeProvider([VALID_INVOICE_JSON, VALID_INVOICE_JSON])),
    )
    payload = {"schema": "invoice", "sample_id": "invoice-001"}

    first_user = client.post(
        "/demo/extract",
        headers={"X-Forwarded-Client-IP": "203.0.113.10"},
        json=payload,
    )
    first_user_retry = client.post(
        "/demo/extract",
        headers={"X-Forwarded-Client-IP": "203.0.113.10"},
        json=payload,
    )
    second_user = client.post(
        "/demo/extract",
        headers={"X-Forwarded-Client-IP": "198.51.100.25"},
        json=payload,
    )

    assert first_user.status_code == 200
    assert first_user.headers["x-demo-remaining"] == "0"
    assert first_user_retry.status_code == 429
    assert second_user.status_code == 200
    assert second_user.headers["x-demo-remaining"] == "0"


def test_demo_extract_rejects_arbitrary_document_text():
    response = client.post(
        "/demo/extract",
        json={
            "schema": "invoice",
            "sample_id": "invoice-001",
            "text": "Arbitrary client-provided document",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"] == "validation_failed"


def test_demo_cors_allows_configured_origin_and_exposes_quota_headers():
    cors_app = create_api_app(
        Settings(
            api_key=TEST_API_KEY,
            demo_cors_origins="https://hub.example, https://preview.example",
        )
    )
    cors_app.dependency_overrides[get_settings] = lambda: Settings(
        api_key=TEST_API_KEY,
        demo_cors_origins="https://hub.example, https://preview.example",
    )
    cors_app.dependency_overrides[get_extractor] = lambda: Extractor(
        FakeProvider([VALID_INVOICE_JSON])
    )
    cors_client = TestClient(cors_app)

    preflight = cors_client.options(
        "/demo/extract",
        headers={
            "Origin": "https://hub.example",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    response = cors_client.post(
        "/demo/extract",
        headers={"Origin": "https://hub.example", "X-API-Key": TEST_API_KEY},
        json={"schema": "invoice", "sample_id": "invoice-001"},
    )

    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "https://hub.example"
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://hub.example"
    assert "X-Demo-Remaining" in response.headers["access-control-expose-headers"]


def test_demo_cors_rejects_unconfigured_origin():
    cors_client = TestClient(
        create_api_app(Settings(demo_cors_origins="https://hub.example"))
    )

    response = cors_client.options(
        "/demo/extract",
        headers={
            "Origin": "https://attacker.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_extract_openapi_documents_pdf_upload():
    openapi = client.get("/openapi.json").json()
    operation = openapi["paths"]["/extract"]["post"]
    request_body = operation["requestBody"]
    multipart_schema = request_body["content"]["multipart/form-data"]["schema"]

    assert multipart_schema["properties"]["file"] == {
        "type": "string",
        "format": "binary",
        "description": "PDF, PNG, JPEG, GIF, TIFF, or BMP document.",
    }
    assert multipart_schema["properties"]["schema"]["enum"] == [
        "invoice",
        "receipt",
        "cv",
    ]
    assert "application/json" in request_body["content"]
    security_name = next(iter(operation["security"][0]))
    assert openapi["components"]["securitySchemes"][security_name] == {
        "type": "apiKey",
        "in": "header",
        "name": "X-API-Key",
    }


def test_demo_openapi_documents_api_key_and_quota_headers():
    openapi = client.get("/openapi.json").json()
    operation = openapi["paths"]["/demo/extract"]["post"]

    assert operation["security"] == [{"APIKeyHeader": []}]
    assert "401" in operation["responses"]
    assert "X-Demo-Remaining" in operation["responses"]["200"]["headers"]
    assert "Retry-After" in operation["responses"]["429"]["headers"]


def test_extract_rejects_unknown_schema():
    response = client.post(
        "/extract",
        json={"schema": "unknown", "text": "Document text"},
    )

    assert response.status_code == 422


def test_extract_rejects_empty_text():
    response = client.post(
        "/extract",
        json={"schema": "invoice", "text": ""},
    )

    assert response.status_code == 422


def test_extract_rejects_missing_api_key():
    anonymous_client = TestClient(app)
    response = anonymous_client.post(
        "/extract",
        json={"schema": "invoice", "text": "Invoice text"},
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "API-Key"


def test_extract_fails_closed_when_api_key_is_unconfigured(monkeypatch):
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_settings,
        lambda: Settings(api_key=None),
    )

    response = client.post(
        "/extract",
        json={"schema": "invoice", "text": "Invoice text"},
    )

    assert response.status_code == 503


def test_extract_rejects_invalid_api_key():
    response = client.post(
        "/extract",
        json={"schema": "invoice", "text": "Invoice text"},
        headers={"x-api-key": "invalid-key"},
    )

    assert response.status_code == 401


def test_extract_rejects_text_over_configured_limit(monkeypatch):
    provider = FakeProvider([VALID_INVOICE_JSON])
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_extractor,
        lambda: Extractor(provider),
    )
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_settings,
        lambda: Settings(api_key=TEST_API_KEY, max_text_characters=3),
    )
    response = client.post("/extract", json={"schema": "invoice", "text": "four"})

    assert response.status_code == 413
    assert response.json()["detail"] == (
        "Document text exceeds the configured length limit."
    )
    assert provider.calls == 0


def test_extract_rejects_request_body_over_configured_limit():
    limited_client = TestClient(
        RequestBodyLimitMiddleware(app, max_body_size=32)
    )

    response = limited_client.post(
        "/extract",
        json={"schema": "invoice", "text": "Invoice text"},
    )

    assert response.status_code == 413
    assert response.json()["detail"] == (
        "Request body exceeds the configured size limit."
    )


def test_extract_rejects_streamed_body_over_configured_limit():
    limited_client = TestClient(
        RequestBodyLimitMiddleware(app, max_body_size=8),
    )

    response = limited_client.post(
        "/extract",
        content=iter([b'{"schema"', b':"invoice"}']),
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 413


def test_extract_is_rate_limited_per_client(monkeypatch):
    provider = FakeProvider([VALID_INVOICE_JSON, VALID_INVOICE_JSON])
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_extractor,
        lambda: Extractor(provider),
    )
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_settings,
        lambda: Settings(
            api_key=TEST_API_KEY,
            rate_limit_requests=2,
            rate_limit_window_seconds=60,
        ),
    )

    payload = {"schema": "invoice", "text": "Invoice text"}
    assert client.post("/extract", json=payload).status_code == 200
    assert client.post("/extract", json=payload).status_code == 200
    response = client.post("/extract", json=payload)

    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    assert provider.calls == 2


def test_rate_limit_uses_cloudflare_client_ip_when_trusted(monkeypatch):
    provider = FakeProvider([VALID_INVOICE_JSON, VALID_INVOICE_JSON])
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_extractor,
        lambda: Extractor(provider),
    )
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_settings,
        lambda: Settings(
            api_key=TEST_API_KEY,
            rate_limit_requests=1,
            trust_cloudflare_ip_header=True,
        ),
    )
    payload = {"schema": "invoice", "text": "Invoice text"}

    first = client.post(
        "/extract",
        json=payload,
        headers={"cf-connecting-ip": "198.51.100.10"},
    )
    repeated = client.post(
        "/extract",
        json=payload,
        headers={"cf-connecting-ip": "198.51.100.10"},
    )
    other_client = client.post(
        "/extract",
        json=payload,
        headers={"cf-connecting-ip": "198.51.100.11"},
    )

    assert first.status_code == 200
    assert repeated.status_code == 429
    assert other_client.status_code == 200


def test_rate_limit_uses_forwarded_ip_only_for_trusted_proxy(monkeypatch):
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_settings,
        lambda: Settings(
            api_key=TEST_API_KEY,
            rate_limit_requests=1,
            rate_limit_window_seconds=60,
        ),
    )
    proxied_client = TestClient(
        ProxyHeadersMiddleware(app, trusted_hosts="*"),
        headers={"x-api-key": TEST_API_KEY},
    )
    payload = {"schema": "invoice", "text": "Invoice text"}

    first = proxied_client.post(
        "/extract",
        json=payload,
        headers={"x-forwarded-for": "198.51.100.10"},
    )
    repeated = proxied_client.post(
        "/extract",
        json=payload,
        headers={"x-forwarded-for": "198.51.100.10"},
    )
    other_client = proxied_client.post(
        "/extract",
        json=payload,
        headers={"x-forwarded-for": "198.51.100.11"},
    )

    assert first.status_code == 200
    assert repeated.status_code == 429
    assert other_client.status_code == 200


def test_rate_limit_ignores_forwarded_ip_from_untrusted_proxy(monkeypatch):
    monkeypatch.setitem(
        api_app.dependency_overrides,
        get_settings,
        lambda: Settings(
            api_key=TEST_API_KEY,
            rate_limit_requests=1,
            rate_limit_window_seconds=60,
        ),
    )
    untrusted_client = TestClient(
        ProxyHeadersMiddleware(app, trusted_hosts=["127.0.0.1"]),
        headers={"x-api-key": TEST_API_KEY},
    )
    payload = {"schema": "invoice", "text": "Invoice text"}

    first = untrusted_client.post(
        "/extract",
        json=payload,
        headers={"x-forwarded-for": "198.51.100.10"},
    )
    repeated_with_forged_ip = untrusted_client.post(
        "/extract",
        json=payload,
        headers={"x-forwarded-for": "198.51.100.11"},
    )

    assert first.status_code == 200
    assert repeated_with_forged_ip.status_code == 429


def test_request_id_and_json_logs_exclude_document_and_api_key(monkeypatch):
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonLogFormatter())
    original_handlers = request_logger.handlers
    request_logger.handlers = [handler]
    try:
        response = client.post(
            "/extract",
            json={"schema": "invoice", "text": "private document contents"},
            headers={"x-api-key": "private-api-key"},
        )
    finally:
        request_logger.handlers = original_handlers
        handler.close()

    request_id = response.headers["x-request-id"]
    uuid.UUID(request_id)
    log_entry = json.loads(stream.getvalue())

    assert response.status_code == 401
    assert log_entry["request_id"] == request_id
    assert log_entry["method"] == "POST"
    assert log_entry["path"] == "/extract"
    assert log_entry["status_code"] == 401
    assert "private document contents" not in stream.getvalue()
    assert "private-api-key" not in stream.getvalue()


def test_extract_rejects_malformed_json():
    response = client.post(
        "/extract",
        content="{",
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Invalid extract request."


def test_extract_rejects_multipart_without_schema():
    response = client.post(
        "/extract",
        files={"file": ("invoice.pdf", b"Invoice text", "application/pdf")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "The 'schema' field is required."


def test_extract_rejects_unsupported_upload_type():
    response = client.post(
        "/extract",
        data={"schema": "invoice"},
        files={"file": ("invoice.txt", b"Invoice text", "text/plain")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == (
        "Only PDF, PNG, JPEG, GIF, TIFF, or BMP uploads are supported."
    )


def test_extract_returns_pdf_error_for_invalid_pdf():
    response = client.post(
        "/extract",
        data={"schema": "invoice"},
        files={"file": ("invoice.pdf", b"not a PDF", "application/pdf")},
    )

    assert response.status_code == 422
    assert response.json()["error"] == "pdf_extraction_failed"
    assert "valid PDF" in response.json()["detail"]


def test_extract_returns_validated_invoice():
    api_app.dependency_overrides[get_extractor] = lambda: Extractor(
        FakeProvider([VALID_INVOICE_JSON])
    )
    try:
        response = client.post(
            "/extract",
            json={"schema": "invoice", "text": "Invoice text"},
        )
    finally:
        api_app.dependency_overrides.pop(get_extractor, None)

    assert response.status_code == 200
    assert response.json()["data"]["invoice_number"] == "INV-001"
    assert response.json()["meta"]["provider"] == "fake"
    assert response.json()["meta"]["retries"] == 0


def test_extract_returns_structured_422_after_retry_fails():
    provider = FakeProvider(["not JSON", "still not JSON"])
    api_app.dependency_overrides[get_extractor] = lambda: Extractor(provider)
    try:
        response = client.post(
            "/extract",
            json={"schema": "invoice", "text": "Invoice text"},
        )
    finally:
        api_app.dependency_overrides.pop(get_extractor, None)

    assert response.status_code == 422
    assert response.json()["error"] == "validation_failed"
    assert response.json()["detail"]
    assert response.json()["meta"]["retries"] == 1
    assert provider.calls == 2


def test_extract_accepts_pdf_upload():
    import pymupdf as fitz

    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Invoice INV-001")
    pdf_bytes = document.tobytes()
    document.close()

    api_app.dependency_overrides[get_extractor] = lambda: Extractor(
        FakeProvider([VALID_INVOICE_JSON])
    )
    try:
        response = client.post(
            "/extract",
            data={"schema": "invoice"},
            files={"file": ("invoice.pdf", pdf_bytes, "application/pdf")},
        )
    finally:
        api_app.dependency_overrides.pop(get_extractor, None)

    assert response.status_code == 200
    assert response.json()["data"]["invoice_number"] == "INV-001"


def test_extract_accepts_image_upload(monkeypatch):
    class FakeOCRProvider:
        max_pages_per_document = None

        def extract_text(self, content, *, filename, content_type):
            assert filename == "invoice.png"
            assert content_type == "image/png"
            return "Invoice INV-001"

    image = Image.new("RGB", (2, 2), "white")
    image_bytes = io.BytesIO()
    image.save(image_bytes, format="PNG")
    monkeypatch.setattr(
        routes,
        "create_ocr_provider",
        lambda settings: FakeOCRProvider(),
    )
    api_app.dependency_overrides[get_extractor] = lambda: Extractor(
        FakeProvider([VALID_INVOICE_JSON])
    )
    try:
        response = client.post(
            "/extract",
            data={"schema": "invoice"},
            files={"file": ("invoice.png", image_bytes.getvalue(), "image/png")},
        )
    finally:
        api_app.dependency_overrides.pop(get_extractor, None)

    assert response.status_code == 200
    assert response.json()["data"]["invoice_number"] == "INV-001"


def test_extract_returns_ocr_unavailable_for_provider_failure(monkeypatch):
    from docextract.app.ocr.base import OCRProviderError

    class FailedOCRProvider:
        max_pages_per_document = None

        def extract_text(self, content, *, filename, content_type):
            raise OCRProviderError("private provider response")

    image = Image.new("RGB", (2, 2), "white")
    image_bytes = io.BytesIO()
    image.save(image_bytes, format="PNG")
    monkeypatch.setattr(
        routes,
        "create_ocr_provider",
        lambda settings: FailedOCRProvider(),
    )
    response = client.post(
        "/extract",
        data={"schema": "invoice"},
        files={"file": ("invoice.png", image_bytes.getvalue(), "image/png")},
    )

    assert response.status_code == 503
    assert response.json()["error"] == "ocr_unavailable"
    assert "private provider response" not in response.text
