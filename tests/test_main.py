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
