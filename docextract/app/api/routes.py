from time import perf_counter
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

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
)
def extract(
    request: ExtractRequest, extractor: Annotated[Extractor, Depends(get_extractor)]
) -> ExtractResponse | JSONResponse:
    start_time = perf_counter()
    document_model = DOCUMENT_SCHEMAS[request.schema_name]
    try:
        result = extractor.extract(request.text, document_model)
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
