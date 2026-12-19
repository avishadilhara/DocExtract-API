from fastapi.testclient import TestClient

from docextract.app.api.routes import get_extractor
from docextract.app.main import app
from docextract.app.services.extractor import Extractor

client = TestClient(app)


class FakeProvider:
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


def test_extract_openapi_documents_pdf_upload():
    request_body = client.get("/openapi.json").json()["paths"]["/extract"]["post"][
        "requestBody"
    ]
    multipart_schema = request_body["content"]["multipart/form-data"]["schema"]

    assert multipart_schema["properties"]["file"] == {
        "type": "string",
        "format": "binary",
    }
    assert multipart_schema["properties"]["schema"]["enum"] == [
        "invoice",
        "receipt",
        "cv",
    ]
    assert "application/json" in request_body["content"]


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


def test_extract_rejects_non_pdf_upload():
    response = client.post(
        "/extract",
        data={"schema": "invoice"},
        files={"file": ("invoice.txt", b"Invoice text", "text/plain")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Only PDF file uploads are supported."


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
    app.dependency_overrides[get_extractor] = lambda: Extractor(
        FakeProvider([VALID_INVOICE_JSON])
    )
    try:
        response = client.post(
            "/extract",
            json={"schema": "invoice", "text": "Invoice text"},
        )
    finally:
        app.dependency_overrides.pop(get_extractor, None)

    assert response.status_code == 200
    assert response.json()["data"]["invoice_number"] == "INV-001"
    assert response.json()["meta"]["retries"] == 0


def test_extract_returns_structured_422_after_retry_fails():
    provider = FakeProvider(["not JSON", "still not JSON"])
    app.dependency_overrides[get_extractor] = lambda: Extractor(provider)
    try:
        response = client.post(
            "/extract",
            json={"schema": "invoice", "text": "Invoice text"},
        )
    finally:
        app.dependency_overrides.pop(get_extractor, None)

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

    app.dependency_overrides[get_extractor] = lambda: Extractor(
        FakeProvider([VALID_INVOICE_JSON])
    )
    try:
        response = client.post(
            "/extract",
            data={"schema": "invoice"},
            files={"file": ("invoice.pdf", pdf_bytes, "application/pdf")},
        )
    finally:
        app.dependency_overrides.pop(get_extractor, None)

    assert response.status_code == 200
    assert response.json()["data"]["invoice_number"] == "INV-001"
