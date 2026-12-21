# Project 01 - Foundations: DocExtract API

A schema-validated LLM extraction service. Send text or a PDF plus a schema name, get back validated JSON, a confidence signal and latency. Built in two weeks, targeting zero operating cost by using hosted free-tier APIs. It is the first project in a series. After Project 01 is complete (Days 12 to 14, tagged `v1.0.0`), the series will be showcased in a single front end, AviDev Labs (Next.js on Vercel), which is planned in section 14 and built as a follow-on.

**Stack:** FastAPI, Pydantic v2, Groq and OpenRouter hosted APIs, a free image-to-text API (to be selected), pytest, Docker, GitHub Actions, and Render Free. Follow-on: AviDev Labs (Next.js, Vercel).

**Target roles:** AI Engineer, Software Engineer with AI, AI Automation Engineer.

## Working agreement

- Treat this as a hands-on learning project whose outcome should demonstrate practical engineering skills to employers.
- Act as the project's tech lead: guide work against the milestones and definition of done, explain important trade-offs, and review decisions and implementation.
- Prefer helping the project owner understand and implement the work over producing unexplained code.
- Keep recommendations grounded in this plan, its zero-cost constraint, and v1 scope. Call out scope changes and meaningful risks before expanding the project.
- Prioritize demonstrable quality: tests, evaluation results, clear documentation, and a working deployment.

## Decisions log

| Decision | Choice | Reason |
|----------|--------|--------|
| Backend host | Render Free Web Service | Free, Docker support, connects to GitHub. The home Ubuntu machine is not reliable enough for a public demo. |
| Inference | Hosted APIs only (Groq primary, OpenRouter fallback) | No local model on the free server. |
| OCR on the server | Tesseract **removed from the deployed image** | Render Free has 0.1 CPU and 512 MB RAM. Tesseract stays in local and CI builds only. |
| Image / scanned input | Free image-to-text API, behind the same provider interface (candidate: OCR.space; alternative: a free vision LLM). Browser-side OCR in the hub as a last resort. | Keeps the server light and the cost at zero. Selection is a Day 12 task. |
| Public demo | Keyless `/demo/extract` endpoint limited to preset synthetic samples, plus rate-limited access for reviewers | Protects free quotas; no secret ever reaches browser code. |
| Front end | AviDev Labs (Next.js, Vercel): one page per project, linked from the static portfolio. **Built after Project 01 v1.0.0**, not during Days 12 to 14. | One showcase for all projects. Keeps Project 01 focused on the backend. See section 14. |
| Sequence | Finish Days 12, 13 and 14 first, then start AviDev Labs | Single-owner project; avoids splitting attention while the deployment risks are still open. |
| Scanned-Sinhala OCR | Deferred for v1; not claimed | The free OCR API cannot be validated for scanned Sinhala with the available fixtures. Sinhala remains a text-input evaluation case. |
| Hosting rule for all projects | Every demo must be cheap to run: preset samples, cached outputs, rate limits, scale to zero | The series stays free. Projects 2 to 5 are checked against this later. |

---

## 1. Goals

- Ship a production-style API, not a notebook.
- Learn the habits every later project depends on: typed contracts, tests, evaluation, containers, CI/CD, deployment.
- Produce a measurable result for the CV (field-level accuracy on a labelled set).
- Keep total cost at zero, and state the demo limits clearly in the front end.

## 2. Scope

**In scope**
- `POST /extract` for text and PDF input
- 3 document types: invoice, receipt, CV
- Validate-and-retry loop on malformed LLM output
- Provider-agnostic LLM client using hosted APIs only (Groq primary, OpenRouter fallback)
- Free hosted image-to-text provider for scanned PDFs and images (replaces server-side Tesseract in production)
- Evaluation script with labelled samples (including some Sinhala)
- Dockerised deployment, CI pipeline, keyless demo endpoint, public API on Render
- Demo access without a front end: Swagger UI at `/docs`, curl examples and a demo video in the README

**Out of scope (for v1)**
- User accounts, databases, fine-tuning, a queue or async job system
- The AviDev Labs front end (follow-on, section 14)
- Scanned-Sinhala OCR support claims

## 3. Architecture

```
AviDev Labs (follow-on) / Swagger / curl  ->  FastAPI on Render Free
                                     (/extract, /demo/extract, /health, /stats)
        |
   Input layer
     |-- text -> used directly
     |-- PDF with text -> pdfplumber / PyMuPDF
     |-- scanned PDF / image -> OCRProvider
            |-- OcrSpaceProvider (free API, candidate)
            |-- local Tesseract (local and CI builds only, INSTALL_OCR=1)
        |
   Extractor: build prompt from Pydantic schema
        |
   LLMClient interface
     |-- Groq (primary)
     |-- OpenRouter (fallback on 429, connection errors, 5xx)
        |
   Validator: parse JSON -> Pydantic model
     |-- invalid -> retry once with error fed back
     |-- still invalid -> 422 with clear reason
        |
   Response: data + metadata (provider, latency, retries, remaining demo runs)
```

### Key decisions

1. **Provider-agnostic clients.** Provider limits and model names change often, so verify current limits before committing. Use Groq first and fall back to OpenRouter on rate limits, connection failures, or server errors; report the selected provider in response metadata. Do not depend on a local model in the hosted service.
2. **OCR behind an interface.** An `OCRProvider` interface with a hosted-API implementation and a Tesseract implementation. The deployed image is built with `INSTALL_OCR=0`; local and CI builds use `INSTALL_OCR=1` so the Tesseract code stays tested.
3. **Pydantic models are the contract.** One model per document type.
4. **Fail loudly.** Return a structured 422 rather than partial or guessed data. If OCR is unavailable or its quota is used up, say so clearly.
5. **Evaluate from day one.** A labelled set and an accuracy report, reused in Projects 2 and 5.
6. **Tests never call a real LLM or OCR service.** Mock the clients so CI is fast, free and deterministic.

## 4. Repository structure

```
docextract/
  app/
    main.py
    config.py
    schemas/        # invoice.py, receipt.py, cv.py
    llm/            # base.py, groq_provider.py, openrouter_provider.py
    ocr/            # base.py, api_provider.py, tesseract_provider.py
    services/       # extractor.py, pdf.py
    api/            # routes.py, demo.py, errors.py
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
| 1 | Repo, venv or `uv`, ruff, pre-commit, FastAPI skeleton, `/health`, first pytest | `pytest` passes locally | Complete |
| 2 | Pydantic schemas for 3 document types, written test-first | Schema unit tests pass | Complete |
| 3 | LLM client interface, hosted API providers, env-var config | Configured providers return text | Complete |
| 4 | `/extract` endpoint, validate-retry loop, structured errors | Bad output returns clean 422 | Complete |
| 5 | PDF text extraction, OCR fallback for scanned pages | Text and PDF inputs both work | Complete (text extraction and OCR provider migration implemented; live English smoke test passed; scanned-Sinhala OCR deferred for v1) |
| 6-7 | Mock LLM in tests, raise coverage | 80%+ coverage on core logic | Complete (94 tests, 91.86% total application coverage) |

### Week 2: production-grade and demo

| Day | Task | Done when | Status |
|-----|------|-----------|--------|
| 8 | Build 20-30 labelled samples, write `eval.py` | Per-field accuracy table printed | Complete (24 synthetic samples; results in README) |
| 9 | Hardening: size limits, rate limiting, API key, JSON logs, request IDs | Abuse cases tested | Complete locally (trusted/untrusted forwarded-IP tests pass; Render proxy behavior still needs verification) |
| 10 | Multi-stage Dockerfile (non-root, healthcheck), `docker-compose.yml` | `docker compose up` works clean | Complete; both `INSTALL_OCR` variants rebuilt and smoke-tested locally |
| 11 | GitHub Actions: lint, test, build image, push to GHCR | Green pipeline on main | Complete — [run 50750068557](https://github.com/avishadilhara/DocExtract-API/actions/runs/50750068557) passed lint, tests, Docker build, and GHCR publish |
| 12 | Make the deployed build Render-ready and deploy (see Day 12 checklist) | Public API URL passes smoke tests | **In progress** — local demo/CORS, OCR comparison, and deploy-hook implementation complete; validation and Render setup remain |
| 13 | Uptime check, `/stats`, full README with diagram, curl examples (including the keyless demo), Swagger notes, eval results, and a short "Limitations" section (demo limits, cold starts, no scanned-Sinhala OCR) | README complete | Not started |
| 14 | 2-minute demo video, LinkedIn post, final README pass, tag `v1.0.0` | Release published | Not started |
| After 14 | Start AviDev Labs (section 14) | Hub plan milestones H1 to H5 | Planned |

### Day 12 checklist

1. **Validate OCR.space before choosing an engine.** Compare Engines 2 and 3 on representative English samples. Record field/text accuracy, failures, latency and the provider limits observed on the account. Scanned-Sinhala OCR validation is deferred for v1 because suitable test fixtures/resources are unavailable; do not claim scanned-Sinhala support.
2. **Add the `OCRProvider` interface.** Implement OCR.space and retain the existing Tesseract adapter for local/CI. Support image uploads and route scanned PDF pages through the selected provider. Mock OCR in CI; preserve text-PDF behavior.
3. **Slim image.** Add the `INSTALL_OCR` build argument. Render builds with `0`; local and CI use `1`. Confirm the image listens on Render's `PORT` variable.
4. **Resource and limit check.** Run the slim container with `--memory=512m --cpus=0.1` and test text, text-PDF, scanned-PDF and image requests. Enforce OCR.space's current per-file/page constraints before making provider calls. (Local check: health, text extraction and image OCR passed; observed memory was 169.7 MiB / 512 MiB. Text-PDF and scanned-PDF still need coverage.)
5. **Real client IP.** Enable Uvicorn proxy headers with a trusted-proxy configuration for Render. Confirm the trusted forwarding behavior and test both legitimate client IP separation and untrusted/spoofed `X-Forwarded-For` headers.
6. **Keyless demo endpoint.** `POST /demo/extract` accepts only preset synthetic sample IDs, with a tight per-IP limit. Return remaining attempts in a response header. Read the CORS allowlist from an environment variable (empty by default). The AviDev Labs domain is added later, when the hub exists.
7. **Render service.** Create a Free Web Service from the Dockerfile with auto-deploy off. Set `OCR_PROVIDER=ocr_space`, `OCR_SPACE_ENGINE=3`, and add `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `API_KEY`, and `OCR_SPACE_API_KEY` as Render environment variables.
8. **Deploy after CI.** Add a final CI job that calls the Render deploy hook, only on `main` and only after lint, tests and the Docker build pass. Store the hook as a GitHub secret.
9. **Smoke tests from outside your network:** `/health`, one text extraction, one text-PDF, one image or scanned PDF, a request without a key (expect 401), and a burst (expect 429). Record the URL and the cold-start time in the README.

**Local implementation checkpoint:** The OCR provider interface, OCR.space/Tesseract adapters, image upload path, scanned-page integration, slim-image build argument, Render `PORT` handling, keyless preset demo, per-IP demo limits, configurable exact-origin CORS, OCR comparison CLI, and CI deploy-hook step are implemented. Both Docker image variants build; the slim image previously passed health, text extraction, and live image OCR at `512 MiB` / `0.1 CPU` (169.7 MiB observed memory), while the local image contains Tesseract English/Sinhala data. GitHub Actions run 50750068557 passed lint, all 94 tests, Docker build, and GHCR publish; the current local suite passes 107 tests at 91.34% coverage. The updated slim image passed a local health check at `512 MiB` / `0.1 CPU` (281.3 MiB observed memory). One synthetic English invoice passed a live OCR.space Engine 2/3 smoke check and a full OCR.space/Groq API smoke check; the latter had one amount-format mismatch under exact string comparison. Broader English OCR evaluation, resource-limited document request checks, Render proxy verification, Render service setup, public smoke tests, and deployment remain pending. Scanned-Sinhala OCR validation is deferred for v1 and is not a Day 12 gate.

## 6. API sketch

```
POST /extract                     (API key required)
{
  "schema": "invoice",
  "text": "...",          // or multipart file upload for PDFs and images
}

POST /demo/extract                (no key; preset sample IDs only)
{ "schema": "invoice", "sample_id": "invoice-03" }

200 OK
{
  "data": { ... validated fields ... },
  "meta": { "provider": "groq", "latency_ms": 840, "retries": 0 }
}
Header: X-Demo-Remaining: 3

422 Unprocessable Entity
{
  "error": "validation_failed",
  "detail": "field 'total' must be a number",
  "meta": { "retries": 1 }
}

422 Unprocessable Entity
{ "error": "ocr_unavailable", "detail": "Image input is temporarily unavailable (daily OCR quota reached)." }
```

Other endpoints: `GET /health`, `GET /stats` (counters reset on spin-down).

## 7. Evaluation plan

- 20-30 documents across the 3 types, including a few Sinhala examples.
- Hand-labelled expected JSON for each.
- `eval.py` reports exact-match accuracy per field and overall, plus average latency and retry rate.
- Re-run after each prompt or model change and record results in the README, with per-schema and per-field tables.
- Add a small English image-input comparison (OCR provider vs. Tesseract) from Day 12. Sinhala examples remain text-input evaluation cases; scanned-Sinhala OCR is not claimed for v1.
- Be explicit that the samples are synthetic and the set is small.

## 8. Production demo plan

- **Backend hosting:** Render Free Web Service on its `onrender.com` hostname. Render is the chosen platform; the Ubuntu machine is not used.
- **Inference:** hosted APIs only (Groq primary, OpenRouter fallback). No Ollama or local inference in the deployment. OpenRouter free models are best-effort.
- **Images and scans:** processed by the selected free image-to-text API, not by Tesseract on Render. Free quotas are small, so the demo states them.
- **Front end:** none during Project 01. Visitors use Swagger UI at `/docs`, the README's curl examples and the demo video. AviDev Labs (section 14) is built afterwards and will call the keyless demo endpoint.
- **Protection:** per-IP rate limit (using the real client IP), input length cap, API key for `/extract`. Never place provider keys or the main API key in browser code. Reviewers who want to try their own input get a separate, revocable key with a tiny quota.
- **Limits shown to users:** the README and the Swagger descriptions state the demo limits; the `X-Demo-Remaining` header shows remaining attempts. AviDev Labs will display them later.
- **Privacy:** do not log document contents. Use synthetic demo documents unless the provider's data policy is acceptable; state data handling in the README.
- **Availability caveat:** Render Free spins down after 15 idle minutes and takes about a minute to wake. The README documents this; AviDev Labs will show a "waking up" state later. Free instance hours are limited per month.
- **Monitoring:** a scheduled GitHub Actions check of `/health` (for example daily). Do not use a frequent ping that hides cold-start behaviour or uses the free hours.

## 9. CI/CD

1. On pushes to `main` and pull requests targeting `main`: Ruff and pytest (mocked LLM and OCR, with coverage threshold), using the `INSTALL_OCR=1` build.
2. On those events: build the Docker image; on pushes to `main`, publish commit-SHA and `latest` tags to GHCR.
3. On pushes to `main`, after everything above passes: call the Render deploy hook (Day 12).
4. A scheduled workflow checks `/health` on the public URL (Day 13).

## 10. Risks and mitigations

| Risk | Mitigation |
|------|------------|
| Free-tier API rate limits or model changes | Provider interfaces, Groq/OpenRouter fallback, recorded evaluation results |
| LLM returns invalid JSON | Validate, retry once with the error, then fail with 422 |
| Tesseract does not fit Render Free | Removed from the deployed image; hosted OCR API behind an interface |
| OCR API quota or language gaps (Sinhala) | Bound English OCR use and return a clear `ocr_unavailable` error; defer scanned-Sinhala support claims in v1 |
| Quota abuse on public demo | Keyless endpoint limited to preset samples, rate limit on real client IP, input caps, revocable reviewer keys |
| Render Free cold starts or monthly hours | Health link, demo video, documented caveat; waking-up state in AviDev Labs later |
| Rate limit counters reset on restart | Accepted for a demo; documented |
| Scope creep | Out-of-scope list above; v1 ends at Day 14; AviDev Labs starts only after `v1.0.0` is tagged |

## 11. Definition of done

- [ ] Public API URL works
- [x] CI is green for the OCR-provider changes (run 50750068557)
- [ ] Tests run without network access (prove with a no-network container run)
- [ ] README includes architecture diagram and eval table
- [ ] Image/scan input works through the free OCR provider
- [ ] Demo works without a front end: `/docs`, README curl examples and keyless demo endpoint verified on the public URL
- [ ] Demo video recorded
- [ ] `v1.0.0` tagged

## 12. CV line (fill in X after evaluation)

> Built and deployed a schema-validated LLM extraction API (FastAPI, Pydantic, Docker, GitHub Actions) with an automated evaluation harness, reaching X% field-level accuracy on a 24-document labelled set across 3 document types, hosted on Render. (Add "showcased in AviDev Labs" once that is live.)

## 13. Next projects

Each is checked against the free-hosting rule before it starts.

2. Sinhala + English RAG with evaluation harness (needs a free Postgres host; Render Free Postgres expires after 30 days, so choose another)
3. Document-to-database automation with n8n (memory-heavy; may need a different host or a recorded demo)
4. Tool-using agent with an MCP server
5. Hero project: Sinhala document-intelligence platform (heavy OCR models; use precomputed results and a video, not a live GPU)

## 14. AviDev Labs (Next.js on Vercel): follow-on after Project 01

**Starts only after Project 01 is complete and `v1.0.0` is tagged.** A separate app that lists every showcased project, with one page per project, linked to and from the static portfolio (https://avisha-dilhara-portfolio.vercel.app/). Visual direction: a console-style dashboard (project cards, status badges, per-project detail pages) that matches the portfolio's look.

**Architecture**
- Next.js App Router, TypeScript, Tailwind, deployed on Vercel's free plan.
- One MDX file per project in `content/projects/`, with typed, Zod-validated frontmatter: `slug`, `title`, `summary`, `status`, `stack`, `repoUrl`, `demoUrl`, `apiUrl`, `limits`, `metrics`.
- Routes: `/` (project index) and `/projects/[slug]` built with `generateStaticParams`; Open Graph image per page.
- Each project page shows: problem, approach, architecture, stack, results, demo limits, live status badge, repo and demo links, lessons learned.
- Status badge calls the project's `/health`; states are online, waking up, offline, limit reached.

**DocExtract page**
- Interactive demo panel calling `/demo/extract`, a "waking the server" state, and a visible "N of M demo runs left" counter.
- Reviewer access: a revocable demo key entered by the visitor, never embedded in the page.

**What to list:** real, showable work only (DocExtract API, the Sinhala OCR research with the IEEE paper link, the Medicine Management System). Do not publish client or employer code, screenshots or details without permission.

| Step | Task | Done when |
|------|------|-----------|
| H1 | Scaffold app, Tailwind, design tokens, layout and nav | Home page renders on a Vercel preview |
| H2 | Content schema, MDX loader, `/projects/[slug]` | A new project is added by dropping in one file |
| H3 | DocExtract page: diagram, eval table, links | Reads well on mobile |
| H4 | Live demo panel, CORS, cold-start and limit states | Works against the public Render API |
| H5 | Open Graph images, metadata, sitemap, Lighthouse check, cross-links with the portfolio | Lighthouse 90+; both sites link to each other |

**Order of work:** complete Days 12, 13 and 14 and tag `v1.0.0` first. Then build H1 to H3 (scaffold, content schema, DocExtract page), then H4 (wire the live demo to the public API, add the hub's domain to the CORS allowlist), then H5 (polish and cross-links). After AviDev Labs is live, add its link to the DocExtract README and the CV line, and tag a `v1.1.0` README update.
