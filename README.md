# DocExtract API

A schema-validated API for extracting structured data from invoices, receipts, and CVs.

## Evaluation results

Evaluated 24 synthetic, schema-labelled samples on 2026-12-19: 8 per document type, including 3 Sinhala samples. The English samples are text-based PDFs; the Sinhala samples are UTF-8 text inputs.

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

The two Ollama validation failures were invoice totals returned with thousands separators (`1,250.00` and `12,500.00`), which the current `Decimal` schema rejects. These are initial results on a small synthetic dataset; latency and accuracy may differ on real documents or other hardware.

### Reproduce

Generated sample files are Git-ignored. Regenerate them before evaluating:

```powershell
uv run python -m eval.generate_samples
uv run python -m eval.eval --provider groq --model openai/gpt-oss-20b
uv run python -m eval.eval --provider ollama --model gemma3:4b
```

Groq evaluation requires local `GROQ_API_KEY` configuration and uses API quota. Ollama evaluation requires Ollama to be running with the selected model available, but does not use Groq quota. See [evaluation instructions](./eval/README.md).