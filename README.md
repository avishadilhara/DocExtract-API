# DocExtract API

A schema-validated FastAPI service for extracting structured JSON from **invoices**, **receipts**, and **CVs** (text, PDF, and image inputs).

**Live showcase:** [AviDev Labs — DocExtract API](https://avidev-labs.vercel.app/projects/docextract-api)

---

## About the project

Raw LLM responses are often inconsistent, malformed, or missing fields. **DocExtract API** wraps LLM extraction behind strict Pydantic v2 contracts, a validate-and-retry loop, pluggable OCR/LLM providers, and an automated evaluation harness so downstream apps receive validated JSON or a clear structured error (`422`) instead of guessed data.

### What it supports
- **Document types:** Invoices, receipts, and CVs
- **Input formats:** Plain text, text-based PDFs, scanned PDFs, and images (PNG, JPEG, GIF, TIFF, BMP)
- **Endpoints:**
  - `POST /extract` — API-key protected extraction with rate limiting and size caps
  - `POST /demo/extract` — keyless synthetic preset demo (`invoice-001`, `receipt-001`, `cv-001`)
  - `GET /health` — public health check

---

## Design reasons

- **Strict schemas over raw text:** Every document type is defined as a Pydantic v2 model. Invalid JSON triggers one retry with the validation error fed back; persistent failures fail loudly with `422`.
- **Provider-agnostic & zero-cost oriented:** Hosted LLM inference runs through a shared interface with **Groq** as primary and **OpenRouter** as automatic fallback on connection errors, rate limits, or server errors (with **Ollama** supported for local evaluation only).
- **Pluggable OCR:** An `OCRProvider` interface uses **OCR.space** for slim hosted deployments and **Tesseract** for local/Docker builds, keeping production lightweight without sacrificing local testing.
- **Built-in guardrails:** Request-size limits, per-IP rate limiting, `X-API-Key` protection for `/extract`, and structured JSON logs with `X-Request-ID` that exclude document contents and API keys.
- **Measurable quality:** Evaluation scripts benchmark accuracy, latency, retries, and validation failures against a labelled dataset instead of relying on ad-hoc checks.

---

## Outcomes & evaluation results

Evaluated on **24 synthetic, schema-labelled samples** (8 per document type, including 3 Sinhala text samples; English samples are text-based PDFs):

### Summary

| Provider / model | Field accuracy | Exact document accuracy | Avg. extraction latency | Retry rate | Validation failures |
|---|---:|---:|---:|---:|---:|
| Groq / `openai/gpt-oss-20b` | 88.5% | 54.2% (13/24) | 4,265 ms | 0.0% (0/24) | 0 |
| Ollama / `gemma3:4b` | 88.5% | 87.5% (21/24) | 5,977 ms | 12.5% (3/24) | 2 |

### Exact-match accuracy by field

| Field | Groq | Ollama |
|---|---:|---:|
| `cv.email` | 100.0% (8/8) | 100.0% (8/8) |
| `cv.full_name` | 100.0% (8/8) | 100.0% (8/8) |
| `cv.skills` | 100.0% (8/8) | 100.0% (8/8) |
| `invoice.currency` | 100.0% (8/8) | 75.0% (6/8) |
| `invoice.invoice_number` | 100.0% (8/8) | 75.0% (6/8) |
| `invoice.issue_date` | 100.0% (8/8) | 75.0% (6/8) |
| `invoice.total` | 25.0% (2/8) | 62.5% (5/8) |
| `invoice.vendor_name` | 100.0% (8/8) | 75.0% (6/8) |
| `receipt.currency` | 100.0% (8/8) | 100.0% (8/8) |
| `receipt.merchant_name` | 100.0% (8/8) | 100.0% (8/8) |
| `receipt.total` | 37.5% (3/8) | 100.0% (8/8) |
| `receipt.transaction_date` | 100.0% (8/8) | 100.0% (8/8) |

### Key findings & engineering outcomes
- **Numeric formatting:** Most Groq exact-match misses came from decimal formatting differences (e.g., `"1250.0"` vs `"1250.00"`), while the two Ollama validation failures were invoice totals containing thousands separators (`1,250.00`, `12,500.00`).
- **End-to-end delivery:** Shipped with automated CI (Ruff, pytest with 80%+ coverage threshold, Docker build, GHCR publishing), deployed via Vercel Python Functions, and integrated with the synthetic demo in AviDev Labs.
- **Limitations:** Results come from a small synthetic dataset and do not represent real-world accuracy. Scanned-Sinhala OCR is deferred for v1 (Sinhala is evaluated as UTF-8 text input). In-memory rate limiting is per instance and resets on restart.

---

## License

Released under the [MIT License](./LICENSE). Configuration options are documented in [`.env.example`](./.env.example), and evaluation instructions live in [`eval/README.md`](./eval/README.md).
