# Project 01 - Foundations: DocExtract API

A schema-validated LLM extraction service. Send text or a PDF plus a schema name, get back validated JSON and latency. Built in two weeks, targeting zero operating cost by using hosted free-tier APIs. It is the first project in a series. The AviDev Labs project hub (Next.js on Vercel) remains the follow-on showcase in section 14; the DocExtract project page and synthetic demo panel were started early and are now deployed.

**Stack:** FastAPI, Pydantic v2, Groq and OpenRouter hosted APIs, OCR.space, pytest, Docker, GitHub Actions, and Vercel (current API host). Render deployment support remains in the repository but is not the active deployment. Follow-on: AviDev Labs (Next.js, Vercel).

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
| Backend host | Vercel Python Functions (current); Render Docker deployment retained as an alternative | Render account setup was blocked during verification; Vercel was configured and deployed instead. |
| Inference | Hosted APIs only (Groq primary, OpenRouter fallback) | No local model on the free server. |
| OCR on the server | OCR.space for hosted image/scanned-PDF OCR; Tesseract retained for local/CI | Vercel does not install the Docker image's Tesseract binary; hosted OCR is configured for the current deployment. |
| Image / scanned input | OCR.space behind the OCR provider interface; Tesseract for local/CI | OCR-plus-LLM image extraction is verified on deployed Vercel for synthetic invoice, receipt, and CV images and through the configured AviDev Labs reviewer upload flow with a real-world image. |
| Public demo | Keyless `/demo/extract` endpoint limited to preset synthetic samples; AviDev Labs calls it through a same-origin server proxy | Protects provider/API secrets and does not accept visitor-supplied documents. Backend limits are best-effort on Vercel and may see the proxy egress IP. |
| Front end | AviDev Labs (Next.js, Vercel): one page per project, linked from the static portfolio; DocExtract page/demo implemented early | The public preset demo and restricted reviewer upload flow are implemented and deployed. Server-only credentials keep the API key out of the browser. See section 14. |
| Sequence | Finish remaining API v1 validation and release work; continue the already-started AviDev Labs hub | The DocExtract demo UI was implemented ahead of the original sequence; remaining deployment checks and release work are still tracked below. |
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
- Dockerised deployment, CI pipeline, keyless demo endpoint, public API on Vercel (Render remains an alternative)
- Demo access without a front end: Swagger UI at `/docs`, curl examples and a demo video in the README

**Out of scope (for v1)**
- User accounts, databases, fine-tuning, a queue or async job system
- The full AviDev Labs project hub (follow-on, section 14; the DocExtract page/demo panel is an early integration)
- Scanned-Sinhala OCR support claims

## 3. Architecture

```
AviDev Labs (DocExtract demo proxy) / Swagger / curl  ->  FastAPI on Vercel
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
| 9 | Hardening: size limits, rate limiting, API key, JSON logs, request IDs | Abuse cases tested | Complete locally (trusted/untrusted forwarded-IP tests pass; Vercel and AviDev proxy client-IP behavior remains unverified) |
| 10 | Multi-stage Dockerfile (non-root, healthcheck), `docker-compose.yml` | `docker compose up` works clean | Complete; both `INSTALL_OCR` variants rebuilt and smoke-tested locally |
| 11 | GitHub Actions: lint, test, build image, push to GHCR | Green pipeline on main | Complete — [run 50750068557](https://github.com/avishadilhara/DocExtract-API/actions/runs/50750068557) passed lint, tests, Docker build, and GHCR publish |
| 12 | Make the deployed build ready and deploy (see Day 12 checklist) | Public API URL passes smoke tests | **Complete for core hosted-image flow** — Vercel deployment is live; health/docs/OpenAPI, all three keyless model presets, and authenticated OCR-plus-LLM image uploads for synthetic invoice, receipt, and CV returned 200. The AviDev Labs server proxy is configured with server-only API/reviewer credentials, and a live real-world image upload through the restricted reviewer flow also worked. Invoice total has a numeric-equivalent string-format mismatch. Scanned-PDF/text-PDF resource and proxy client-IP checks remain limited follow-up work. |
| 13 | Uptime check, `/stats`, full README with diagram, curl examples (including the keyless demo), Swagger notes, eval results, and a short "Limitations" section (demo limits, cold starts, no scanned-Sinhala OCR) | README complete | **In progress** — README includes configuration, Vercel setup, demo usage/limits, evaluation results, and limitations; architecture diagram, `/stats`, and scheduled public uptime check remain outstanding. |
| 14 | 2-minute demo video, LinkedIn post, final README pass, tag `v1.0.0` | Release published | Not started |
| After 14 | Complete the AviDev Labs hub (section 14) | Hub plan milestones H1 to H5 | **Started early** — DocExtract content page, proxy, and synthetic demo UI are deployed; remaining hub polish and cross-links are tracked in section 14. |

### Day 12 checklist

1. **Validate OCR.space before choosing an engine.** Compare Engines 2 and 3 on representative English samples. Record field/text accuracy, failures, latency and the provider limits observed on the account. Scanned-Sinhala OCR validation is deferred for v1 because suitable test fixtures/resources are unavailable; do not claim scanned-Sinhala support.
2. **Add the `OCRProvider` interface.** Implement OCR.space and retain the existing Tesseract adapter for local/CI. Support image uploads and route scanned PDF pages through the selected provider. Mock OCR in CI; preserve text-PDF behavior.
3. **Slim image.** Add the `INSTALL_OCR` build argument. Render builds with `0`; local and CI use `1`. Confirm the image listens on Render's `PORT` variable.
4. **Resource and limit check.** Run the slim container with `--memory=512m --cpus=0.1` and test text, text-PDF, scanned-PDF and image requests. Enforce OCR.space's current per-file/page constraints before making provider calls. (Local check: health and text extraction passed; an image OCR check used about 169.7 MiB / 512 MiB. Text-PDF and scanned-PDF requests under these limits still need coverage.)
5. **Real client IP.** Configure forwarded-header trust only for the hosting boundary. Vercel deployment health is verified, but client-IP propagation and per-visitor isolation through the AviDev Labs server proxy remain unverified; the backend may see shared proxy egress IPs and its in-memory limiter is best-effort.
6. **Keyless demo endpoint.** `POST /demo/extract` accepts only preset synthetic sample IDs, with a tight per-IP limit and `X-Demo-Remaining`. The AviDev Labs UI calls it through its server-side `/api/demo/docextract-api` proxy, so browser CORS is not required for this integration. Direct browser-to-backend calls would require an exact-origin `DEMO_CORS_ORIGINS` allowlist.
7. **Vercel service.** Configure the FastAPI function and hosted OCR/LLM credentials in Vercel (never commit or expose secrets). The API is deployed at `https://doc-extract-api-sigma.vercel.app/`; `/health`, `/docs`, and `/openapi.json` returned 200, and unauthenticated `/extract` returned 401. The local Render/Docker deployment path remains available but is not the live host.
8. **Deploy after CI.** The GitHub Actions deploy-hook job is Render-specific and skips when its secret is absent. The active Vercel deployment uses Vercel Git integration; verify that its production deployment corresponds to the latest `main` commit when shipping backend changes.
9. **Smoke tests from outside your network:** `/health`, valid keyless extraction, text extraction, text-PDF, one image or scanned PDF, unauthenticated `/extract` (expect 401), and rate-limit behavior. Health/docs/OpenAPI, the 401 behavior, and all three keyless preset model requests are verified; each preset returned 200 from Groq with zero retries. Authenticated image uploads made from rasterized synthetic invoice, receipt, and CV PDFs also returned 200 from Groq with zero retries after OCR. All expected fields matched semantically; invoice total was `"1250.0"` rather than the exact label string `"1250.00"`. The live AviDev Labs restricted reviewer proxy also successfully processed a real-world image. The public AviDev Labs preset proxy's live valid-response check remains pending. Authenticated text extraction, scanned-PDF extraction, text-PDF/resource-limit checks, and proxy/client-IP behavior remain pending. Record deployment URL and cold-start timing in the README after those checks.

**Checkpoint as of 2026-12-27:** The OCR provider interface, OCR.space/Tesseract adapters, image upload path, scanned-page integration, slim-image build argument, `PORT` handling, keyless preset demo, per-IP demo limits, exact-origin CORS option, OCR comparison CLI, and Render-specific CI deploy-hook job are implemented. Both Docker image variants have built. The slim image passed local health, text extraction, and an image OCR request under `512 MiB` / `0.1 CPU` (about 169.7 MiB observed memory); resource-limited text-PDF and scanned-PDF checks remain pending. GitHub Actions run 50750068557 passed lint, tests, Docker build, and GHCR publish; the latest local suite recorded 107 tests at 91.34% coverage. The API is deployed on Vercel at `https://doc-extract-api-sigma.vercel.app/`; read-only checks of `/health`, `/docs`, and `/openapi.json` passed, and unauthenticated `/extract` returned 401. One request for each keyless preset (`invoice-001`, `receipt-001`, `cv-001`) returned 200 from Groq with zero retries. Authenticated image uploads of rasterized synthetic invoice, receipt, and CV PDFs also returned 200 from Groq with zero retries after OCR. All expected fields matched semantically; invoice total was `"1250.0"` rather than exact label string `"1250.00"`. AviDev Labs deployed its DocExtract page, public synthetic preset proxy, synthetic previews, and restricted reviewer-upload flow with server-only credentials. A live real-world image upload through the configured restricted upload flow worked end-to-end. The public and restricted UI changes pass lint/build and mock integration checks. Scanned-PDF/text-PDF extraction, resource-limited document requests, proxy client-IP isolation, scheduled uptime monitoring, demo video, release tag, and scanned-Sinhala OCR remain pending or deferred.

## 6. API sketch

```
POST /extract                     (API key required)
{
  "schema": "invoice",
  "text": "...",          // or multipart file upload for PDFs and images
}

POST /demo/extract                (no key; preset sample IDs only)
{ "schema": "invoice", "sample_id": "invoice-001" }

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

Other endpoints: `GET /health`. A `/stats` endpoint is still a Day 13 candidate, not currently implemented or deployed.

## 7. Evaluation plan

- 20-30 documents across the 3 types, including a few Sinhala examples.
- Hand-labelled expected JSON for each.
- `eval.py` reports exact-match accuracy per field and overall, plus average latency and retry rate.
- Re-run after each prompt or model change and record results in the README, with per-schema and per-field tables.
- Add a small English image-input comparison (OCR provider vs. Tesseract) from Day 12. Sinhala examples remain text-input evaluation cases; scanned-Sinhala OCR is not claimed for v1.
- Be explicit that the samples are synthetic and the set is small.

## 8. Production demo plan

- **Backend hosting:** Vercel Python Functions at `https://doc-extract-api-sigma.vercel.app/`. Render/Docker deployment support remains in the repository as an alternative; the Ubuntu machine is not used.
- **Inference:** hosted APIs only (Groq primary, OpenRouter fallback). No Ollama or local inference in the deployment. OpenRouter free models are best-effort.
- **Images and scans:** processed by OCR.space on Vercel, not by Tesseract in the hosted function. Free quotas are small, so the README and AviDev Labs demo disclose limits.
- **Front end:** the DocExtract project detail and synthetic demo panel are already deployed in AviDev Labs (section 14); `/docs` and README curl examples remain available.
- **Protection:** in-memory per-IP limits, input length caps, and API-key protection for `/extract`. The public AviDev Labs proxy only allows the three documented synthetic samples; it never sends the authenticated API key to the browser. Vercel serverless and proxy egress behavior means per-visitor isolation is best-effort, not a global quota.
- **Limits shown to users:** the README and Swagger describe backend demo limits; the AviDev Labs UI displays the returned `X-Demo-Remaining` value with a shared/best-effort caveat.
- **Privacy:** do not log document contents. The public demo is synthetic-only. The restricted reviewer flow must be used only by authorized testers with suitable documents and provider data-policy awareness; it should not expose real-world uploads publicly.
- **Availability caveat:** Vercel serverless cold starts and provider delays may affect first-request latency. The UI warns that the first request can take longer; measure and document actual cold-start behavior.
- **Monitoring:** a scheduled GitHub Actions check of `/health` is still pending. Do not use a frequent ping that hides cold-start behavior.

## 9. CI/CD

1. On pushes to `main` and pull requests targeting `main`: Ruff and pytest (mocked LLM and OCR, with coverage threshold), using the `INSTALL_OCR=1` build.
2. On those events: build the Docker image; on pushes to `main`, publish commit-SHA and `latest` tags to GHCR.
3. The optional Render deploy-hook job is implemented but is not the active deployment path. Vercel Git integration deploys the Vercel app independently of this workflow.
4. A scheduled workflow should check `/health` on the public URL (Day 13); this is not implemented yet.

## 10. Risks and mitigations

| Risk | Mitigation |
|------|------------|
| Free-tier API rate limits or model changes | Provider interfaces, Groq/OpenRouter fallback, recorded evaluation results |
| LLM returns invalid JSON | Validate, retry once with the error, then fail with 422 |
| Tesseract is unavailable in the Vercel function | OCR.space is configured for hosted image/scanned-PDF OCR; Tesseract remains in local/CI Docker builds |
| OCR API quota or language gaps (Sinhala) | Bound English OCR use and return a clear `ocr_unavailable` error; defer scanned-Sinhala support claims in v1 |
| Quota abuse on public demo | Keyless endpoint limited to preset samples and rate-limited; AviDev proxy allows only those samples; Vercel/proxy IP isolation is best-effort |
| Vercel serverless cold starts and per-instance quota limits | Health link, demo UI, documented best-effort quota caveat; measure first-request latency |
| Rate limit counters reset on restart | Accepted for a demo; documented |
| Scope creep | Out-of-scope list above; v1 ends at Day 14; the DocExtract AviDev Labs panel was an early, limited integration, while the full hub remains section 14 work |

## 11. Definition of done

- [x] Public API keyless preset extraction works (invoice, receipt, and CV each returned 200; see the documented invoice total formatting caveat)
- [x] CI is green for the OCR-provider changes (run 50750068557)
- [ ] Tests run without network access (prove with a no-network container run)
- [ ] README includes architecture diagram and eval table (evaluation table is present; architecture diagram remains outstanding)
- [x] Synthetic image uploads for invoice, receipt, and CV pass through OCR plus model extraction on the deployed Vercel API (one sample each; invoice total has a numeric-equivalent string-format mismatch)
- [x] Live real-world image extraction works through the configured AviDev Labs restricted reviewer upload flow
- [ ] Scanned-PDF extraction works through the deployed Vercel service (not yet verified; text-PDF and resource-limited upload checks also remain pending)
- [x] Valid extraction verified through the deployed AviDev Labs restricted reviewer proxy
- [ ] Public keyless preset extraction verified through the deployed AviDev Labs proxy (direct backend preset calls pass; the public proxy's live valid-response check remains pending)
- [ ] Demo video recorded
- [ ] `v1.0.0` tagged

## 12. CV line (fill in X after evaluation)

> Built and deployed a schema-validated LLM extraction API (FastAPI, Pydantic, Docker, GitHub Actions) with an automated evaluation harness, reaching 88.5% field-level accuracy on a 24-document synthetic labelled set across 3 document types; deployed on Vercel and showcased in AviDev Labs. (Initial synthetic evaluation; not a real-world accuracy claim.)

## 13. Next projects

Each is checked against the free-hosting rule before it starts.

2. Sinhala + English RAG with evaluation harness (needs a free Postgres host; Render Free Postgres expires after 30 days, so choose another)
3. Document-to-database automation with n8n (memory-heavy; may need a different host or a recorded demo)
4. Tool-using agent with an MCP server
5. Hero project: Sinhala document-intelligence platform (heavy OCR models; use precomputed results and a video, not a live GPU)

## 14. AviDev Labs (Next.js on Vercel): follow-on after Project 01

**The full project hub remains the follow-on after Project 01.** The app has already been scaffolded and deployed, and its DocExtract page/demo were implemented early while backend v1 work continued. The hub lists showcased projects with one page per project and links to/from the static portfolio (https://avisha-dilhara-portfolio.vercel.app/). Visual direction: a console-style dashboard (project cards, status badges, per-project detail pages) that matches the portfolio's look.

**Architecture**
- Next.js App Router, TypeScript, Tailwind, deployed on Vercel's free plan.
- Project content currently lives in typed `lib/projects.ts` (no database or MDX content loader).
- Routes: `/` (project index) and `/projects/[slug]` built with `generateStaticParams`; project metadata is present.
- Each project page shows: problem, approach, architecture, stack, results, demo limits, live status badge, repo and demo links, lessons learned.
- DocExtract health/docs links are available; an automated live health badge and uptime monitoring are still to be completed.

**DocExtract page**
- Deployed page: <https://avidev-labs.vercel.app/projects/docextract-api>.
- The public panel calls the AviDev Labs same-origin proxy, which forwards only preset synthetic samples to `/demo/extract`.
- The panel shows synthetic previews and returned remaining attempts, and discloses that limits may be shared/best-effort. No access code or API key is used for the public preset-only demo.
- A collapsed restricted reviewer-upload section forwards PDF/PNG/JPEG files to authenticated `/extract` using server-only credentials. The route validates size, MIME, extension, signature, and the schema.
- UI success and 429 states were tested with mocked responses. Direct calls to the backend returned 200 for invoice, receipt, and CV presets. The public proxy's live valid-response check remains pending. The live restricted proxy successfully processed a real-world image.

**What to list:** real, showable work only (DocExtract API, the Sinhala OCR research with the IEEE paper link, the Medicine Management System). Do not publish client or employer code, screenshots or details without permission.

| Step | Task | Done when |
|------|------|-----------|
| H1 | Scaffold app, Tailwind, design tokens, layout and nav | Home page renders on Vercel | **Complete** |
| H2 | Typed project content and `/projects/[slug]` pages | Project details are data-driven from `lib/projects.ts` | **Complete** (uses typed TS data, not the originally proposed MDX loader) |
| H3 | DocExtract project detail, evaluation table, and links | DocExtract page renders with sourced project content | **Complete** |
| H4 | Live demo proxy/panel, cold-start and limit states | Panel works against the public Vercel API | **Complete for integration** — public and restricted proxies/UI are deployed and configured; lint/build/mock checks pass, direct preset backend calls pass, and a live real-world image extraction succeeded through the restricted proxy. The public proxy's live valid-response check remains pending. |
| H5 | Open Graph metadata, sitemap, Lighthouse check, cross-links with the portfolio | Lighthouse 90+; both sites link to each other | **In progress** — project metadata exists; sitemap, Lighthouse measurement, and reciprocal portfolio link still need verification |

**Current order:** verify the public keyless preset once through the deployed AviDev Labs proxy, finish remaining resource/text-PDF/scanned-PDF checks, complete monitoring and architecture documentation, and finish the demo video and `v1.0.0` release. In parallel, complete H5's accessibility/performance and cross-link checks. The AviDev Labs server proxies mean direct-browser CORS allowlisting is not required for the current integration. After the hub is complete, add its link to the DocExtract README and CV line, then decide whether a `v1.1.0` documentation update is needed.
