# Project 01 - Foundations: DocExtract API

A schema-validated LLM extraction service. Send text or a PDF plus a schema name, get back validated JSON, a confidence signal and latency. Built in two weeks, targeting zero operating cost by using hosted free-tier inference APIs.

**Stack:** FastAPI, Pydantic v2, Groq and OpenRouter hosted APIs, pytest, Docker, GitHub Actions, Render.

**Target roles:** AI Engineer, Software Engineer with AI, AI Automation Engineer.

## Working agreement

- Treat this as a hands-on learning project whose outcome should demonstrate practical engineering skills to employers.
- Act as the project's tech lead: guide work against the milestones and definition of done, explain important trade-offs, and review decisions and implementation.
- Prefer helping the project owner understand and implement the work over producing unexplained code.
- Keep recommendations grounded in this plan, its zero-cost constraint, and v1 scope. Call out scope changes and meaningful risks before expanding the project.
- Prioritize demonstrable quality: tests, evaluation results, clear documentation, and a working deployment.

---

## 1. Goals

- Ship a production-style API, not a notebook.
- Learn the habits every later project depends on: typed contracts, tests, evaluation, containers, CI/CD, deployment.
- Produce a measurable result for the CV (field-level accuracy on a labelled set).
- Keep total cost at zero.

## 2. Scope

**In scope**
- `POST /extract` for text and PDF input
- 3 document types: invoice, receipt, CV
- Validate-and-retry loop on malformed LLM output
- Provider-agnostic LLM client using hosted APIs only (Groq primary, OpenRouter fallback)
- Evaluation script with labelled samples (including some Sinhala)
- Dockerised deployment, CI pipeline, public demo page

**Out of scope (for v1)**
- User accounts, databases, fine-tuning, a queue or async job system

## 3. Architecture

```
Client / Demo page
        |
   FastAPI (/extract, /health, /stats)
        |
   Input layer: text or PDF -> clean text (pdfplumber / PyMuPDF)
        |
   Extractor: build prompt from Pydantic schema
        |
   LLMClient interface
     |-- HostedProvider (Groq / OpenRouter free tier)
        |
   Validator: parse JSON -> Pydantic model
     |-- invalid -> retry once with error fed back
     |-- still invalid -> 422 with clear reason
        |
   Response: data + metadata (provider, latency, retries)
```

### Key decisions

1. **Provider-agnostic client.** Provider limits and model names change often, so verify current limits before committing. Use Groq first and fall back to OpenRouter on rate limits, connection failures, or server errors; report the selected provider in response metadata. Do not depend on a local model in the hosted service.
2. **Pydantic models are the contract.** One model per document type.
3. **Fail loudly.** Return a structured 422 rather than partial or guessed data.
4. **Evaluate from day one.** A labelled set and an accuracy report, reused in Projects 2 and 5.
5. **Tests never call a real LLM.** Mock the client so CI is fast, free and deterministic.

## 4. Repository structure

```
docextract/
  app/
    main.py
    config.py
    schemas/        # invoice.py, receipt.py, cv.py
    llm/            # base.py, groq_provider.py, openrouter_provider.py
    services/       # extractor.py, pdf.py
    api/            # routes.py, errors.py
  tests/
  eval/
    samples/        # input documents
    labels/         # expected JSON
    eval.py
  Dockerfile
  docker-compose.yml
  pyproject.toml
  .github/workflows/ci.yml
  README.md
  PROJECT_PLAN.md
```

## 5. Two-week schedule

### Week 1: build the core

| Day | Task | Done when | Status |
|-----|------|-----------|--------|
| 1 | Repo, venv or `uv`, ruff, pre-commit, FastAPI skeleton, `/health`, first pytest | `pytest` passes locally | Complete — `uv`, Ruff, pytest and pre-commit configured; `/health` tested |
| 2 | Pydantic schemas for 3 document types, written test-first | Schema unit tests pass | Complete — invoice, receipt and CV schemas with tests |
| 3 | LLM client interface, hosted API providers, env-var config | Configured providers return text | Complete — provider interface, Groq integration and environment-based configuration |
| 4 | `/extract` endpoint, validate-retry loop, structured errors | Bad output returns clean 422 | Complete — extraction endpoint retries invalid output once, then returns structured errors |
| 5 | PDF text extraction, fallback for scanned pages | Text and PDF inputs both work | Complete — PDF text extraction with OCR fallback for scanned pages |
| 6-7 | Mock LLM in tests, raise coverage | 80%+ coverage on core logic | Complete — mocked-provider tests; 37 tests at the milestone, now 65 tests and 90.82% total application coverage |

### Week 2: production-grade and demo

| Day | Task | Done when | Status |
|-----|------|-----------|--------|
| 8 | Build 20-30 labelled samples, write `eval.py` | Per-field accuracy table printed | Complete — 24 synthetic labelled samples; Groq and Ollama results recorded in README |
| 9 | Hardening: size limits, rate limiting, API key, JSON logs, request IDs | Abuse cases tested | Complete — 65 tests pass; 90.82% total application coverage; abuse cases tested |
| 10 | Multi-stage Dockerfile (non-root, healthcheck), `docker-compose.yml` | `docker compose up` works clean | Complete — image built; container healthy and verified non-root with English/Sinhala OCR |
| 11 | GitHub Actions: lint, test, build image, push to GHCR | Green pipeline on main | Complete — run 50723787530 passed lint, tests, Docker build and GHCR publish on `main` |
| 12 | Deploy FastAPI as a Render Web Service with hosted inference; add a separate demo page | Public API URL works | Not started |
| 13 | Uptime monitoring, `/stats`, full README with diagram, curl examples, eval results | README complete | Not started — evaluation results are documented; other README and monitoring work remains |
| 14 | 2-minute demo video, LinkedIn post, tag `v1.0.0` | Release published | Not started |

**Progress through Day 11:**

- **Days 1-7 — Core API:** Set up the Python project with `uv`, Ruff and pre-commit; added FastAPI health checks, Pydantic schemas for invoices/receipts/CVs, hosted LLM provider integrations, `/extract` validation with one retry, PDF text extraction and OCR fallback. Tests use mocked providers rather than real LLM calls.
- **Day 8 — Evaluation:** Added 24 synthetic labelled samples (8 per schema, including 3 Sinhala text samples) and the evaluation CLI. Recorded results include 88.5% field accuracy for Groq `openai/gpt-oss-20b` and historical Ollama `gemma3:4b`; results and limitations are documented in the README.
- **Day 9 — Hardening:** Added request/text size limits, API-key authentication, per-IP rate limiting, JSON request logs and request IDs. Tests cover abuse cases and verify logs omit document contents and API keys. OpenRouter is available as the hosted fallback. The current suite passes 65 tests with 90.82% total application coverage. A small OpenRouter comparison is documented in the README; upstream HTTP 429s mean it does not establish a reliable free-model winner. Generated evaluation inputs and labels are Git-ignored and can be recreated with `uv run python -m eval.generate_samples`.
- **Day 10 — Containers:** Added a multi-stage, non-root Docker image with English and Sinhala Tesseract language packs, a `/health` healthcheck and Compose configuration that passes credentials through environment variables. Verified the image build and Compose startup, healthy `/health` response, non-root `app` user and `eng`/`sin` OCR languages; stopped and removed the test container and network afterward.
- **Day 11 — CI/CD:** Added GitHub Actions to run Ruff and pytest on pushes to `main` and pull requests targeting `main`, build the Docker image, and publish commit-SHA and `latest` tags to GHCR on pushes to `main`. Run [50723787530](https://github.com/avishadilhara/DocExtract-API/actions/runs/50723787530) completed successfully.

## 6. API sketch

```
POST /extract
{
  "schema": "invoice",
  "text": "...",          // or multipart file upload for PDFs
}

200 OK
{
  "data": { ... validated fields ... },
  "meta": { "provider": "hosted", "latency_ms": 840, "retries": 0 }
}

422 Unprocessable Entity
{
  "error": "validation_failed",
  "detail": "field 'total' must be a number",
  "meta": { "retries": 1 }
}
```

Other endpoints: `GET /health`, `GET /stats`.

## 7. Evaluation plan

- 20-30 documents across the 3 types, including a few Sinhala examples.
- Hand-labelled expected JSON for each.
- `eval.py` reports exact-match accuracy per field and overall, plus average latency and retry rate.
- Re-run after each prompt or model change and record results in the README.

## 8. Production demo plan

- **Backend hosting:** Deploy the FastAPI application as a Render Free Web Service and use its `onrender.com` hostname. Render is the chosen backend platform; do not depend on the unreliable Ubuntu machine.
- **Inference:** Use hosted APIs only (Groq primary, OpenRouter fallback). Do not run Ollama or another local inference service in the Render deployment. OpenRouter free models are best-effort because availability and rate limits vary.
- **Demo page:** If a browser UI is added, host it separately as a Render Static Site and have it call the public API.
- **Protection:** per-IP rate limit, input length cap, and server-side API key. Never expose the API key or provider keys in browser code.
- **Fallback:** use Groq first and OpenRouter on retryable provider failures; report the selected provider in `meta`. Keep provider keys in Render environment variables.
- **Privacy:** do not log document contents. Use synthetic demo documents unless the configured inference provider's data policy is acceptable; state data handling in the README.
- **Availability caveat:** Render Free services spin down after inactivity and the next request can take about a minute. Link `/health` and the demo video in the README.
- **Monitoring:** monitor `/health` without configuring a frequent ping that hides the free service's cold-start behavior or consumes its included hours.

## 9. CI/CD

1. On pushes to `main` and pull requests targeting `main`: Ruff and pytest (mocked LLM, with coverage threshold).
2. On those events: build the Docker image; on pushes to `main`, publish commit-SHA and `latest` tags to GHCR.
3. Deployment: not configured yet; Day 12 deploys to Render from the connected repository or a deploy hook.

## 10. Risks and mitigations

| Risk | Mitigation |
|------|------------|
| Free-tier API rate limits or model changes | Provider interface, Groq/OpenRouter fallback, and recorded evaluation results |
| LLM returns invalid JSON | Validate, retry once with the error, then fail with 422 |
| Quota abuse on public demo | Rate limit, input caps, demo key |
| Render Free cold starts or service limits | Health link, demo video, and documented availability caveat |
| Scope creep | Out-of-scope list above; v1 ends at Day 14 |

## 11. Definition of done

- [ ] Public URL works
- [x] CI is green
- [ ] Tests run without network access
- [ ] README includes architecture diagram and eval table
- [ ] Demo video recorded
- [ ] `v1.0.0` tagged

## 12. CV line (fill in X after evaluation)

> Built and deployed a schema-validated LLM extraction API (FastAPI, Pydantic, Docker, GitHub Actions) with an automated evaluation harness, reaching X% field-level accuracy across 3 document types, hosted on Render.

## 13. Next projects

2. Sinhala + English RAG with evaluation harness
3. Document-to-database automation with n8n
4. Tool-using agent with an MCP server
5. Hero project: Sinhala document-intelligence platform
