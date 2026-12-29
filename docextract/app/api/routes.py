from time import perf_counter
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from docextract.app.api.dependencies import (
    enforce_rate_limit,
    get_demo_client_ip,
    get_settings,
    require_api_key,
)
from docextract.app.config import Settings
from docextract.app.llm.base import ProviderError, ProviderUnavailableError
from docextract.app.llm.fallback import FallbackProvider
from docextract.app.llm.groq_provider import GroqProvider
from docextract.app.llm.openrouter_provider import OpenRouterProvider
from docextract.app.ocr.base import OCRInputTooLargeError, OCRProviderError
from docextract.app.ocr.factory import create_ocr_provider
from docextract.app.schemas.extraction import (
    DOCUMENT_SCHEMAS,
    DemoExtractRequest,
    DocumentSchemaName,
    ExtractErrorResponse,
    ExtractMetadata,
    ExtractRequest,
    ExtractResponse,
)
from docextract.app.services.extractor import (
    ExtractionValidationError,
    Extractor,
)
from docextract.app.services.image import ImageExtractionError, extract_text_from_image
from docextract.app.services.pdf import PDFExtractionError, extract_text_from_pdf

router = APIRouter()
IMAGE_CONTENT_TYPES = {
    ".bmp": "image/bmp",
    ".gif": "image/gif",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
}
DEMO_SAMPLES: dict[str, tuple[DocumentSchemaName, str]] = {
    "invoice-001": (
        "invoice",
        (
            "INVOICE\n"
            "Invoice number: INV-DEMO-001\n"
            "Vendor: Cedar Finch Studio\n"
            "Issue date: 2025-01-12\n"
            "Total due: USD 1,250.00"
        ),
    ),
    "receipt-001": (
        "receipt",
        (
            "SALES RECEIPT\n"
            "Merchant: Willow Corner Market\n"
            "Date: 2025-01-16\n"
            "Total paid: USD 18.42"
        ),
    ),
    "cv-001": (
        "cv",
        (
            "CURRICULUM VITAE\n"
            "Name: Maya Ellery\n"
            "Email: maya.ellery@example.com\n"
            "Skills: Python, SQL, Data analysis"
        ),
    ),
}


def get_extractor(settings: Annotated[Settings, Depends(get_settings)]) -> Extractor:
    providers = []
    provider_configs = (
        (
            "Groq",
            settings.groq_api_key,
            settings.groq_model,
            GroqProvider,
        ),
        (
            "OpenRouter",
            settings.openrouter_api_key,
            settings.openrouter_model,
            OpenRouterProvider,
        ),
    )
    for name, api_key, model, provider_type in provider_configs:
        has_key = api_key is not None and bool(api_key.get_secret_value())
        has_model = model is not None and bool(model.strip())
        if has_key != has_model:
            raise HTTPException(
                status_code=503,
                detail=f"Configure both {name} API key and model.",
            )
        if has_key:
            providers.append(provider_type(settings))

    if not providers:
        raise HTTPException(
            status_code=503,
            detail="No hosted LLM provider is configured.",
        )
    return Extractor(FallbackProvider(providers))


@router.post(
    "/extract",
    response_model=ExtractResponse,
    responses={
        413: {
            "description": (
                "Request body, document text, or OCR provider file/page limit exceeded."
            )
        },
        401: {"description": "Missing or invalid API key."},
        429: {"description": "Rate limit exceeded."},
        503: {"description": "API key, OCR provider, or hosted LLM providers are unavailable."},
        502: {"model": ExtractErrorResponse},
        422: {"model": ExtractErrorResponse},
    },
    dependencies=[Depends(enforce_rate_limit), Depends(require_api_key)],
    tags=["Extraction"],
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "required": ["schema", "text"],
                        "properties": {
                            "schema": {
                                "type": "string",
                                "enum": ["invoice", "receipt", "cv"],
                            },
                            "text": {"type": "string", "minLength": 1},
                        },
                    }
                },
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["schema"],
                        "properties": {
                            "schema": {
                                "type": "string",
                                "enum": ["invoice", "receipt", "cv"],
                            },
                            "text": {"type": "string"},
                            "file": {
                                "type": "string",
                                "format": "binary",
                                "description": (
                                    "PDF, PNG, JPEG, GIF, TIFF, or BMP document."
                                ),
                            },
                        },
                    }
                },
            },
        }
    },
)
async def extract(
    request: Request,
    extractor: Annotated[Extractor, Depends(get_extractor)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ExtractResponse | JSONResponse:
    content_type = request.headers.get("content-type", "")

    if "multipart/form-data" in content_type:
        form = await request.form()
        schema_name = form.get("schema")
        text = form.get("text")
        uploaded_file = form.get("file")

        if not isinstance(schema_name, str):
            return _request_validation_error("The 'schema' field is required.")

        if hasattr(uploaded_file, "filename") and hasattr(uploaded_file, "read"):
            if not uploaded_file.filename:
                return _request_validation_error("The uploaded file must have a filename.")
            filename = uploaded_file.filename
            suffix = filename.rpartition(".")[2].lower()
            extension = f".{suffix}" if suffix else ""
            file_bytes = await uploaded_file.read()
            if extension != ".pdf" and extension not in IMAGE_CONTENT_TYPES:
                return _request_validation_error(
                    "Only PDF, PNG, JPEG, GIF, TIFF, or BMP uploads are supported."
                )
            ocr_provider = create_ocr_provider(settings)
            try:
                if extension == ".pdf":
                    text = await run_in_threadpool(
                        extract_text_from_pdf,
                        file_bytes,
                        ocr_provider=ocr_provider,
                    )
                elif extension in IMAGE_CONTENT_TYPES:
                    text = await run_in_threadpool(
                        extract_text_from_image,
                        file_bytes,
                        filename=filename,
                        content_type=IMAGE_CONTENT_TYPES[extension],
                        ocr_provider=ocr_provider,
                    )
            except OCRInputTooLargeError as exc:
                return JSONResponse(status_code=413, content={"detail": str(exc)})
            except OCRProviderError:
                return _ocr_error(
                    "Image OCR is temporarily unavailable; check the provider key, "
                    "quota, and service status."
                )
            except PDFExtractionError as exc:
                return _pdf_error(str(exc), retries=0)
            except ImageExtractionError as exc:
                return _image_error(str(exc))
        elif not isinstance(text, str) or not text.strip():
            return _request_validation_error("Provide 'text' or upload a document 'file'.")
    else:
        try:
            payload = await request.json()
            extract_request = ExtractRequest.model_validate(payload)
        except (ValidationError, ValueError, TypeError):
            return _request_validation_error("Invalid extract request.")
        schema_name = extract_request.schema_name
        text = extract_request.text

    if len(text) > settings.max_text_characters:
        return JSONResponse(
            status_code=413,
            content={"detail": "Document text exceeds the configured length limit."},
        )

    document_model = DOCUMENT_SCHEMAS.get(schema_name)
    if document_model is None:
        return _request_validation_error("Unknown document schema.")

    start_time = perf_counter()
    try:
        result = extractor.extract(text, document_model)
    except ExtractionValidationError as exc:
        error_response = ExtractErrorResponse(
            error="validation_failed",
            detail=exc.detail,
            meta={"retries": exc.retries},
        )
        return JSONResponse(
            status_code=422,
            content=error_response.model_dump(mode="json"),
        )
    except ProviderUnavailableError:
        return _provider_error(
            status_code=503,
            error="provider_unavailable",
            detail="Configured LLM providers are temporarily unavailable.",
        )
    except ProviderError:
        return _provider_error(
            status_code=502,
            error="provider_error",
            detail="The configured LLM provider could not process the request.",
        )

    latency_ms = round((perf_counter() - start_time) * 1000)

    return ExtractResponse(
        data=result.data,
        meta=ExtractMetadata(
            provider=result.provider,
            latency_ms=latency_ms,
            retries=result.retries,
        ),
    )


@router.post(
    "/demo/extract",
    response_model=ExtractResponse,
    responses={
        200: {
            "headers": {
                "X-Demo-Remaining": {
                    "description": "Remaining demo requests in this rate-limit window.",
                    "schema": {"type": "integer"},
                }
            }
        },
        401: {"description": "Missing or invalid API key."},
        413: {"description": "Request body exceeds the configured size limit."},
        422: {
            "model": ExtractErrorResponse,
            "headers": {
                "X-Demo-Remaining": {
                    "description": "Remaining demo requests in this rate-limit window.",
                    "schema": {"type": "integer"},
                }
            },
        },
        429: {
            "description": "Demo rate limit exceeded.",
            "headers": {
                "Retry-After": {
                    "description": "Seconds until another demo request is allowed.",
                    "schema": {"type": "integer"},
                },
                "X-Demo-Remaining": {
                    "description": "Zero when the client has exhausted the demo limit.",
                    "schema": {"type": "integer"},
                },
            },
        },
        502: {"model": ExtractErrorResponse},
        503: {
            "description": "API key authentication is not configured or hosted LLM providers are unavailable.",
            "model": ExtractErrorResponse,
        },
    },
    dependencies=[Depends(require_api_key)],
    tags=["Demo"],
)
async def demo_extract(
    request: Request,
    extractor: Annotated[Extractor, Depends(get_extractor)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> JSONResponse:
    client_ip = get_demo_client_ip(request, settings)
    remaining, retry_after = request.app.state.rate_limiter.check_with_remaining(
        f"demo:{client_ip}",
        settings.demo_rate_limit_requests,
        settings.demo_rate_limit_window_seconds,
    )
    if retry_after is not None:
        return JSONResponse(
            status_code=429,
            content={"detail": "Demo rate limit exceeded."},
            headers={
                "Retry-After": str(retry_after),
                "X-Demo-Remaining": "0",
            },
        )

    try:
        payload = await request.json()
        demo_request = DemoExtractRequest.model_validate(payload)
    except (ValidationError, ValueError, TypeError):
        return _demo_response(_request_validation_error("Invalid demo request."), remaining)

    sample = DEMO_SAMPLES.get(demo_request.sample_id)
    if sample is None or sample[0] != demo_request.schema_name:
        return _demo_response(
            _request_validation_error("Unknown sample ID for the requested schema."),
            remaining,
        )

    start_time = perf_counter()
    try:
        result = extractor.extract(sample[1], DOCUMENT_SCHEMAS[demo_request.schema_name])
    except ExtractionValidationError as exc:
        error_response = ExtractErrorResponse(
            error="validation_failed",
            detail=exc.detail,
            meta={"retries": exc.retries},
        )
        response = JSONResponse(
            status_code=422,
            content=error_response.model_dump(mode="json"),
        )
        return _demo_response(response, remaining)
    except ProviderUnavailableError:
        response = _provider_error(
            status_code=503,
            error="provider_unavailable",
            detail="Configured LLM providers are temporarily unavailable.",
        )
        return _demo_response(response, remaining)
    except ProviderError:
        response = _provider_error(
            status_code=502,
            error="provider_error",
            detail="The configured LLM provider could not process the request.",
        )
        return _demo_response(response, remaining)

    latency_ms = round((perf_counter() - start_time) * 1000)
    extraction_response = ExtractResponse(
        data=result.data,
        meta=ExtractMetadata(
            provider=result.provider,
            latency_ms=latency_ms,
            retries=result.retries,
        ),
    )
    return _demo_response(
        JSONResponse(content=extraction_response.model_dump(mode="json")),
        remaining,
    )


def _demo_response(response: JSONResponse, remaining: int) -> JSONResponse:
    response.headers["X-Demo-Remaining"] = str(remaining)
    return response


def _request_validation_error(detail: str) -> JSONResponse:
    error_response = ExtractErrorResponse(
        error="validation_failed",
        detail=detail,
        meta={"retries": 0},
    )
    return JSONResponse(
        status_code=422,
        content=error_response.model_dump(mode="json"),
    )


def _pdf_error(detail: str, retries: int) -> JSONResponse:
    error_response = ExtractErrorResponse(
        error="pdf_extraction_failed",
        detail=detail,
        meta={"retries": retries},
    )
    return JSONResponse(
        status_code=422,
        content=error_response.model_dump(mode="json"),
    )


def _image_error(detail: str) -> JSONResponse:
    error_response = ExtractErrorResponse(
        error="image_extraction_failed",
        detail=detail,
        meta={"retries": 0},
    )
    return JSONResponse(
        status_code=422,
        content=error_response.model_dump(mode="json"),
    )


def _ocr_error(detail: str) -> JSONResponse:
    error_response = ExtractErrorResponse(
        error="ocr_unavailable",
        detail=detail,
        meta={"retries": 0},
    )
    return JSONResponse(
        status_code=503,
        content=error_response.model_dump(mode="json"),
    )


def _provider_error(
    status_code: int,
    error: str,
    detail: str,
) -> JSONResponse:
    error_response = ExtractErrorResponse(
        error=error,
        detail=detail,
        meta={"retries": 0},
    )
    return JSONResponse(
        status_code=status_code,
        content=error_response.model_dump(mode="json"),
    )
