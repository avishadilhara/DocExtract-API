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
| `OCR_PROVIDER` | `tesseract` | OCR implementation: `tesseract` locally or `ocr_space` for a slim hosted deployment |
| `OCR_SPACE_API_KEY` | unset | OCR.space credential; required when `OCR_PROVIDER=ocr_space` and scanned input is used |
| `OCR_SPACE_ENGINE` | `3` | OCR.space engine (`2` or `3`); evaluate both against the project's English and Sinhala samples |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1` | Uvicorn trusted-proxy IPs for `X-Forwarded-For`; configure only for the hosting proxy |
| `MAX_REQUEST_SIZE_BYTES` | `5242880` | Maximum request body size (5 MiB) |
| `MAX_TEXT_CHARACTERS` | `1000000` | Maximum document text length |
| `RATE_LIMIT_REQUESTS` | `30` | Requests allowed per rate-limit window |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | Rate-limit window duration |
| `DEMO_RATE_LIMIT_REQUESTS` | `3` | Keyless demo runs allowed per client IP |
| `DEMO_RATE_LIMIT_WINDOW_SECONDS` | `3600` | Keyless demo rate-limit window in seconds |
| `DEMO_CORS_ORIGINS` | empty | Comma-separated exact browser origins allowed to call `/demo/extract` |
| `TRUST_CLOUDFLARE_IP_HEADER` | `false` | Use `CF-Connecting-IP` for rate limiting only when the app is reachable exclusively through Cloudflare Tunnel |

`/extract` requires the `X-API-Key` header and is rate-limited per client IP. Uvicorn trusts forwarded headers only from `FORWARDED_ALLOW_IPS`; never trust arbitrary client-provided `X-Forwarded-For` values. On Render, configure this for the Render proxy boundary and verify the forwarded address during deployment. The limiter is in-memory and applies per application process. When both model providers are configured, Groq is tried first and OpenRouter is used if Groq has a connection failure, rate limit, or server error. Request logs are JSON, include a generated `X-Request-ID`, and exclude document contents and API keys. `/health` remains public.

At least one complete provider pair (`*_API_KEY` and `*_MODEL`) must be configured. OpenRouter model IDs and free availability can change; `z-ai/glm-5.3:free` is one free option, not a guaranteed permanent endpoint. The evaluation tools can discover currently listed free models compatible with the app's JSON response mode.

## Keyless synthetic demo

`POST /demo/extract` accepts only the preset synthetic samples `invoice-001`, `receipt-001`, and `cv-001`; callers cannot submit document text or files. It does not require `X-API-Key`. The per-IP limit defaults to 3 requests per hour and applies separately from the authenticated `/extract` limit. Successful and validation-error responses include `X-Demo-Remaining`; rate-limited responses return `429`, `Retry-After`, and `X-Demo-Remaining: 0`. The limit is in-memory and resets when the service restarts.

Example request:

```json
{
  "schema": "invoice",
  "sample_id": "invoice-001"
}
```

For a local request:

```powershell
$body = @{ schema = "invoice"; sample_id = "invoice-001" } | ConvertTo-Json
$response = Invoke-WebRequest http://localhost:8000/demo/extract -Method Post -ContentType "application/json" -Body $body
$response.Content
$response.Headers["X-Demo-Remaining"]
```

Set `DEMO_CORS_ORIGINS` to the exact origin(s) of the browser app, separated by commas, for example `https://hub.example.com,https://preview.example.com`. Leave it empty until the front end exists. CORS is not authentication; non-browser clients remain subject to the preset-only input and IP rate limit.

The OCR engine comparison uses only synthetic English samples and makes real OCR.space requests. Generate the ignored samples first, set `OCR_SPACE_API_KEY` locally, then run:

```powershell
uv run python -m eval.compare_ocr
```

The command compares engines 2 and 3 on six documents (two each for invoices, receipts, and CVs) and reports failures, character error rate, exact-text matches, and latency. It does not call an LLM or include scanned-Sinhala support.

## Vercel deployment (alternative)

The FastAPI application can also run on Vercel's Python Functions runtime. Vercel uses the `tool.vercel.entrypoint` in `pyproject.toml` and the function bundle exclusions in `vercel.json`; it does not build or run the Dockerfile. The Docker and Render files remain for those deployment targets.

Import the repository root with the FastAPI preset. Configure these production environment variables in Vercel (never upload `.env`):

- `OCR_PROVIDER=ocr_space`
- `OCR_SPACE_ENGINE=3`
- `OCR_SPACE_API_KEY`
- `GROQ_API_KEY` and `GROQ_MODEL`
- `API_KEY`
- `MAX_REQUEST_SIZE_BYTES=4194304` to stay below Vercel's default 4.5 MB request-body limit

Optionally configure both `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` for fallback. Set `DEMO_CORS_ORIGINS` to the exact browser origin when a front end exists. Do not set `FORWARDED_ALLOW_IPS=*` for Vercel; verify the client IP delivered to the ASGI app before relying on IP-based quotas.

Vercel does not install the Tesseract system binary from the Dockerfile. OCR.space must be configured for image and scanned-PDF uploads. The in-memory rate limiter is per serverless instance, not a shared global quota, so it is best-effort on Vercel's scaling runtime. The current GitHub Actions deploy-hook job is Render-specific; Vercel's Git integration can deploy commits independently of that job unless deployments are configured to wait for CI.

## Run with Docker Compose

Set `API_KEY` and at least one provider key/model pair in your local `.env` file, then build and start the API:

```powershell
docker compose up --build
```

The API is available at `http://localhost:8000`; verify the service with `Invoke-RestMethod http://localhost:8000/health`. Compose binds the port to localhost only. Provider credentials are passed through as environment variables and are not included in the image. Compose builds with Tesseract for local OCR by default. Set `OCR_PROVIDER=ocr_space` and `OCR_SPACE_API_KEY` to test the hosted OCR provider. Image uploads support PNG, JPEG, GIF, TIFF and BMP; PDFs retain local text extraction and OCR scanned pages through the selected provider.

OCR.space receives uploaded images and rendered scanned-PDF pages only when selected. Its free plan has a 1 MB per-file limit, 25,000 requests per month, and a 500-request daily limit per source IP; Engine 3 has a separate 1,000-conversion monthly limit. This service also caps OCR.space scans at three scanned pages per PDF to bound provider calls. Recheck the provider limits before deployment. Sinhala remains represented in text-input evaluation; scanned-Sinhala OCR is deferred for v1 and is not claimed. The API key must remain server-side.

### OCR.space smoke check

On 2026-12-21, OCR.space Engines 2 and 3 were called with a PNG rasterized from the synthetic `invoice-001.pdf` sample. Both returned all five expected invoice fields exactly; Engine 3 also added a Markdown heading. This is a one-document connectivity and parsing smoke check, not an accuracy benchmark. Broader English OCR evaluation remains pending; scanned-Sinhala OCR is deferred for v1.

A full `/extract` smoke check then used OCR.space Engine 3 and Groq on the same image. The API returned `200 OK` with no retries and four of five fields exactly matching the label. The amount was returned as `"1250.0"` instead of `"1250.00"`; these are numerically equal, but differ under the evaluator's current exact string comparison. This is one sample and does not establish accuracy.

To stop the service, run `docker compose down`. Without provider credentials, the container still starts and `/health` works, but `/extract` returns `503` until authentication and a hosted provider are configured.

The OCR build variants were locally verified on 2026-12-21: the slim image built to 672 MB without Tesseract, and the local/CI image built to 803 MB with Tesseract `eng` and `sin` data. The slim image passed `/health`, text extraction and live image OCR under Docker limits of 512 MiB memory and 0.1 CPU; observed memory was about 170 MiB. Text-based and scanned PDF requests under those limits still need a separate check.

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