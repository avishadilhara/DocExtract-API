import json

import pymupdf as fitz

from docextract.app.config import Settings
from docextract.app.llm.ollama_provider import OllamaProvider
from docextract.app.services.extractor import Extractor
from eval.eval import (
    create_provider,
    evaluate_cases,
    load_cases,
    summarize_results,
)


class FakeProvider:
    def __init__(self, outputs: list[str]):
        self.outputs = outputs
        self.calls = 0

    def generate(self, prompt: str) -> str:
        output = self.outputs[self.calls]
        self.calls += 1
        return output


def test_evaluator_can_select_ollama_without_groq_credentials():
    settings = Settings(
        _env_file=None,
    )

    provider = create_provider(
        "ollama",
        settings,
        model_name="test-local-model",
    )

    assert isinstance(provider, OllamaProvider)
    assert provider._model == "test-local-model"


def _write_label(labels_dir, sample_id, schema, input_file, expected):
    label = {
        "schema": schema,
        "language": "en",
        "input_file": input_file,
        "expected": expected,
    }
    (labels_dir / f"{sample_id}.json").write_text(
        json.dumps(label),
        encoding="utf-8",
    )


def test_evaluation_scores_text_pdf_and_retry_failure(tmp_path):
    samples_dir = tmp_path / "samples"
    labels_dir = tmp_path / "labels"
    samples_dir.mkdir()
    labels_dir.mkdir()

    cv_text = "RESUME\nName: Maya Ellery\nEmail: maya.ellery@example.com\nSkills: Python, SQL"
    (samples_dir / "cv-001.txt").write_text(cv_text, encoding="utf-8")
    cv_expected = {
        "full_name": "Maya Ellery",
        "email": "maya.ellery@example.com",
        "skills": ["Python", "SQL"],
    }
    _write_label(labels_dir, "cv-001", "cv", "cv-001.txt", cv_expected)

    invoice_text = "INVOICE\nInvoice number: INV-001"
    (samples_dir / "invoice-001.txt").write_text(invoice_text, encoding="utf-8")
    invoice_expected = {
        "invoice_number": "INV-001",
        "vendor_name": "Example Studio",
        "issue_date": "2025-01-12",
        "total": "125.50",
        "currency": "USD",
    }
    _write_label(
        labels_dir,
        "invoice-001",
        "invoice",
        "invoice-001.txt",
        invoice_expected,
    )

    receipt_document = fitz.open()
    receipt_page = receipt_document.new_page()
    receipt_page.insert_text(
        (72, 72),
        "RECEIPT\nMerchant: Willow Market\nDate: 2025-02-14\nTotal: USD 18.42",
    )
    (samples_dir / "receipt-001.pdf").write_bytes(receipt_document.tobytes())
    receipt_document.close()
    receipt_expected = {
        "merchant_name": "Willow Market",
        "transaction_date": "2025-02-14",
        "total": "18.42",
        "currency": "USD",
    }
    _write_label(
        labels_dir,
        "receipt-001",
        "receipt",
        "receipt-001.pdf",
        receipt_expected,
    )

    provider = FakeProvider(
        [
            json.dumps(cv_expected),
            "not JSON",
            "still not JSON",
            json.dumps(receipt_expected),
        ]
    )
    cases = load_cases(labels_dir, samples_dir)
    results = evaluate_cases(cases, Extractor(provider))
    summary = summarize_results(results)

    assert provider.calls == 4
    assert [result.case.sample_id for result in results] == [
        "cv-001",
        "invoice-001",
        "receipt-001",
    ]
    assert summary.correct_fields == 7
    assert summary.total_fields == 12
    assert round(summary.overall_accuracy, 2) == 58.33
    assert summary.exact_documents == 2
    assert summary.total_documents == 3
    assert round(summary.exact_document_accuracy, 2) == 66.67
    assert summary.failed_documents == 1
    assert summary.retried_documents == 1
    assert round(summary.retry_rate, 2) == 33.33
    assert summary.total_retries == 1
    assert summary.field_accuracy["cv.full_name"].correct == 1
    assert summary.field_accuracy["invoice.total"].correct == 0
