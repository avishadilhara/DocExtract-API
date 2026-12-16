# Project 01 - Foundations: DocExtract API

A schema-validated LLM extraction service. Send text or a PDF plus a schema name, get back validated JSON, a confidence signal and latency. Built in two weeks, targeting zero operating cost by using Groq's free tier and local Ollama.

**Stack:** FastAPI, Pydantic v2, Groq hosted API and local Ollama, pytest, Docker, GitHub Actions, Cloudflare Tunnel.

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
- Provider-agnostic LLM client (Groq hosted API + local Ollama)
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
     |-- HostedProvider (Groq / Gemini / OpenRouter free tier)
     |-- OllamaProvider (local Ollama server)
        |
   Validator: parse JSON -> Pydantic model
     |-- invalid -> retry once with error fed back
     |-- still invalid -> 422 with clear reason
        |
   Response: data + metadata (provider, latency, retries)
```

### Key decisions

1. **Provider-agnostic client.** Provider limits and model names change often, so verify current limits before committing. On Groq rate limits or outages, fall back to local Ollama when it is available and report the provider in response metadata.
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
    llm/            # base.py, hosted.py, ollama.py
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

| Day | Task | Done when |
|-----|------|-----------|
| 1 | Repo, venv or `uv`, ruff, pre-commit, FastAPI skeleton, `/health`, first pytest | `pytest` passes locally |
| 2 | Pydantic schemas for 3 document types, written test-first | Schema unit tests pass |
| 3 | LLM client interface, hosted provider, Ollama provider, env-var config | Both providers return text |
| 4 | `/extract` endpoint, validate-retry loop, structured errors | Bad output returns clean 422 |
| 5 | PDF text extraction, fallback for scanned pages | Text and PDF inputs both work |
| 6-7 | Mock LLM in tests, raise coverage | 80%+ coverage on core logic |

### Week 2: production-grade and demo

| Day | Task | Done when |
|-----|------|-----------|
| 8 | Build 20-30 labelled samples, write `eval.py` | Per-field accuracy table printed |
| 9 | Hardening: size limits, rate limiting, API key, JSON logs, request IDs | Abuse cases tested |
| 10 | Multi-stage Dockerfile (non-root, healthcheck), `docker-compose.yml` | `docker compose up` works clean |
| 11 | GitHub Actions: lint, test, build image, push to GHCR | Green pipeline on main |
| 12 | Deploy to Ubuntu box behind Cloudflare Tunnel, add demo page | Public URL works |
| 13 | Uptime monitoring, `/stats`, full README with diagram, curl examples, eval results | README complete |
| 14 | 2-minute demo video, LinkedIn post, tag `v1.0.0` | Release published |

**Day 1 status: Complete.** `uv run pytest`, `uv run ruff check .`, and `uv run pre-commit run --all-files` pass. The Git pre-commit hook is installed.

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

- **Hosting:** existing Ubuntu machine, Docker Compose, Cloudflare Tunnel (no open ports), subdomain such as `extract.<your-domain>`.
- **Protection:** per-IP rate limit, input length cap, low-privilege demo key on the demo page, so strangers cannot drain the free LLM quota.
- **Fallback:** on Groq rate limits or outages, use local Ollama and report it in `meta`; the host must have Ollama running with the selected model available.
- **Privacy:** do not log document contents. State in the README that demo data is not stored.
- **Availability caveat:** a home machine goes down with power or network. Link `/health` and the demo video in the README so visitors still see the project working.
- **Monitoring:** UptimeRobot free tier on `/health`.

## 9. CI/CD

1. On every push: ruff, pytest (mocked LLM), coverage report.
2. On main: build the Docker image and push to GHCR.
3. Deploy: self-hosted runner or SSH pulls the new image and restarts via Compose.

## 10. Risks and mitigations

| Risk | Mitigation |
|------|------------|
| Free-tier rate limits or model changes | Provider interface plus local Ollama fallback |
| LLM returns invalid JSON | Validate, retry once with the error, then fail with 422 |
| Quota abuse on public demo | Rate limit, input caps, demo key |
| Home server downtime | Health link, demo video, uptime monitor |
| Scope creep | Out-of-scope list above; v1 ends at Day 14 |

## 11. Definition of done

- [ ] Public URL works
- [ ] CI is green
- [ ] Tests run without network access
- [ ] README includes architecture diagram and eval table
- [ ] Demo video recorded
- [ ] `v1.0.0` tagged

## 12. CV line (fill in X after evaluation)

> Built and deployed a schema-validated LLM extraction API (FastAPI, Pydantic, Docker, GitHub Actions) with an automated evaluation harness, reaching X% field-level accuracy across 3 document types, served live via Cloudflare Tunnel.

## 13. Next projects

2. Sinhala + English RAG with evaluation harness
3. Document-to-database automation with n8n
4. Tool-using agent with an MCP server
5. Hero project: Sinhala document-intelligence platform
