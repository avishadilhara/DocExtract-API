import pytest

from docextract.app.schemas.invoice import Invoice
from docextract.app.services.extractor import (
    ExtractionValidationError,
    Extractor,
)


class FakeProvider:
    name = "fake"

    def __init__(self, outputs: list[str]):
        self.outputs = outputs
        self.calls = 0
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        output = self.outputs[self.calls]
        self.calls += 1
        return output


VALID_INVOICE_JSON = (
    '{"invoice_number":"INV-001","vendor_name":"Example Ltd",'
    '"issue_date":"2026-12-01","total":"125.50","currency":"USD"}'
)


def test_extract_returns_validated_invoice_without_retry():
    provider = FakeProvider([VALID_INVOICE_JSON])
    extractor = Extractor(provider)

    result = extractor.extract("Invoice text", Invoice)

    assert result.data == {
        "invoice_number": "INV-001",
        "vendor_name": "Example Ltd",
        "issue_date": "2026-12-01",
        "total": "125.50",
        "currency": "USD",
    }
    assert result.retries == 0
    assert provider.calls == 1


def test_extract_retries_invalid_json_once():
    provider = FakeProvider(["not JSON", VALID_INVOICE_JSON])
    extractor = Extractor(provider)

    result = extractor.extract("Invoice text", Invoice)

    assert result.retries == 1
    assert provider.calls == 2
    assert "previous response was invalid" in provider.prompts[1]


def test_extract_raises_after_second_invalid_response():
    provider = FakeProvider(["not JSON", "still not JSON"])
    extractor = Extractor(provider)

    with pytest.raises(ExtractionValidationError) as exc_info:
        extractor.extract("Invoice text", Invoice)

    assert exc_info.value.retries == 1
    assert provider.calls == 2
