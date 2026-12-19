from time import perf_counter
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from docextract.app.config import Settings
from docextract.app.llm.groq_provider import GroqProvider
from docextract.app.schemas.extraction import (
    DOCUMENT_SCHEMAS,
    ExtractErrorResponse,
    ExtractMetadata,
    ExtractRequest,
    ExtractResponse,
)
from docextract.app.services.extractor import (
    ExtractionValidationError,
    Extractor,
)
from docextract.app.services.pdf import PDFExtractionError, extract_text_from_pdf

router = APIRouter()


def get_extractor() -> Extractor:
    settings = Settings()
    provider = GroqProvider(settings)
    return Extractor(provider)


@router.post(
    "/extract",
    response_model=ExtractResponse,
    responses={422: {"model": ExtractErrorResponse}},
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
                            "file": {"type": "string", "format": "binary"},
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
            if not uploaded_file.filename or not uploaded_file.filename.lower().endswith(".pdf"):
                return _request_validation_error("Only PDF file uploads are supported.")
            try:
                text = extract_text_from_pdf(await uploaded_file.read())
            except PDFExtractionError as exc:
                return _pdf_error(str(exc), retries=0)
        elif not isinstance(text, str) or not text.strip():
            return _request_validation_error("Provide 'text' or upload a PDF 'file'.")
    else:
        try:
            payload = await request.json()
            extract_request = ExtractRequest.model_validate(payload)
        except (ValidationError, ValueError, TypeError):
            return _request_validation_error("Invalid extract request.")
        schema_name = extract_request.schema_name
        text = extract_request.text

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

    latency_ms = round((perf_counter() - start_time) * 1000)

    return ExtractResponse(
        data=result.data,
        meta=ExtractMetadata(
            provider="groq", latency_ms=latency_ms, retries=result.retries
        ),
    )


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
