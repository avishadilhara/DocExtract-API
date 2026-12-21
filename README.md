# DocExtract API

A schema-validated API for extracting structured data from invoices, receipts, and CVs.

## Configuration

The application reads configuration from environment variables or a local `.env` file:

| Variable | Default | Description |
|---|---:|---|
| `API_KEY` | unset | Required by `/extract`; requests receive `503` until configured |
| `GROQ_API_KEY` | unset | Optional hosted primary provider credential |
| `GROQ_MODEL` | unset | Groq model ID; required when `GROQ_API_KEY` is set |
| `OPENROUTER_API_KEY` | unset | Optional hosted fallback provider credential |
| `OPENROUTER_MODEL` | unset | OpenRouter model ID; required when `OPENROUTER_API_KEY` is set |
| `MAX_REQUEST_SIZE_BYTES` | `5242880` | Maximum request body size (5 MiB) |
| `MAX_TEXT_CHARACTERS` | `1000000` | Maximum document text length |
| `RATE_LIMIT_REQUESTS` | `30` | Requests allowed per rate-limit window |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | Rate-limit window duration |
| `TRUST_CLOUDFLARE_IP_HEADER` | `false` | Use `CF-Connecting-IP` for rate limiting only when the app is reachable exclusively through Cloudflare Tunnel |

`/extract` requires the `X-API-Key` header and is rate-limited per client IP. The limiter is in-memory and applies per application process. When both model providers are configured, Groq is tried first and OpenRouter is used if Groq has a connection failure, rate limit, or server error. Request logs are JSON, include a generated `X-Request-ID`, and exclude document contents and API keys. `/health` remains public.

At least one complete provider pair (`*_API_KEY` and `*_MODEL`) must be configured. OpenRouter model IDs and free availability can change; `z-ai/glm-5.3:free` is one free option, not a guaranteed permanent endpoint. The evaluation tools can discover currently listed free models compatible with the app's JSON response mode.

## Run with Docker Compose

Set `API_KEY` and at least one provider key/model pair in your local `.env` file, then build and start the API:

```powershell
docker compose up --build
```

The API is available at `http://localhost:8000`; verify the service with `Invoke-RestMethod http://localhost:8000/health`. Compose binds the port to localhost only. Provider credentials are passed through as environment variables and are not included in the image. Scanned-PDF OCR uses Tesseract with English and Sinhala language packs; more languages can be added as needed.

To stop the service, run `docker compose down`. Without provider credentials, the container still starts and `/health` works, but `/extract` returns `503` until authentication and a hosted provider are configured.

### Provider roles and evaluated models

| Provider | Role | Configuration | Evaluated model |
|---|---|---|---|
| Groq | Hosted primary; tried first when configured | `GROQ_API_KEY`, `GROQ_MODEL` | `openai/gpt-oss-20b` |
| OpenRouter | Hosted model router; tried after Groq on retryable provider errors, or usable by itself | `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | Free candidates are listed below; the service currently configures one model at a time |
| Ollama | Local evaluation only; not part of the hosted Render inference path | `OLLAMA_MODEL`, optional `OLLAMA_BASE_URL` | `gemma3:4b` |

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

### OpenRouter free-model smoke test

On 2026-12-21, the live catalog exposed 9 free models supporting the app's JSON response mode. Four completed a three-sample comparison (one English CV, invoice, and receipt); all scored 91.7% field accuracy (11/12 fields) and 66.7% exact-document accuracy (2/3). The other five returned HTTP 429 due to upstream shared-pool rate limits.

| Model | Result |
|---|---|
| `google/gemma-4-26b-a4b-it:free` | Unavailable during test (HTTP 429) |
| `google/gemma-4-31b-it:free` | Unavailable during test (HTTP 429) |
| `liquid/lfm-3-1.7b:free` | Completed; 91.7% field, 2/3 exact documents |
| `nvidia/nemotron-3.5-super-vl:free` | Completed; 91.7% field, 2/3 exact documents |
| `prime-intellect/intellect-4:free` | Unavailable during test (HTTP 429) |
| `recursive/flint-v1.1:free` | Completed; 91.7% field, 2/3 exact documents |
| `~recursive/flint-latest:free` | Completed; 91.7% field, 2/3 exact documents |
| `z-ai/glm-5.3:free` | Unavailable during test (HTTP 429) |
| `~z-ai/glm-latest:free` | Unavailable during test (HTTP 429) |

This small smoke test is not enough to establish a reliable winner, and the benchmark does not change production routing. See [evaluation instructions](./eval/README.md) to rerun a bounded comparison.

### Reproduce

Generated sample files are Git-ignored. Regenerate them before evaluating:

```powershell
uv run python -m eval.generate_samples
uv run python -m eval.eval --provider groq --model openai/gpt-oss-20b
uv run python -m eval.eval --provider ollama --model gemma3:4b
```

Groq evaluation requires local `GROQ_API_KEY` configuration and uses API quota. Ollama evaluation requires Ollama to be running with the selected model available, but does not use Groq quota. See [evaluation instructions](./eval/README.md).