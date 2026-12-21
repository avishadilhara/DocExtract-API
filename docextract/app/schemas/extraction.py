from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from docextract.app.schemas.cv import CV
from docextract.app.schemas.invoice import Invoice
from docextract.app.schemas.receipt import Receipt

DocumentSchemaName = Literal["invoice", "receipt", "cv"]

DOCUMENT_SCHEMAS: dict[DocumentSchemaName, type[BaseModel]] = {
    "invoice": Invoice,
    "receipt": Receipt,
    "cv": CV,
}


class ExtractRequest(BaseModel):
    schema_name: DocumentSchemaName = Field(alias="schema")
    text: str = Field(min_length=1)


class DemoExtractRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_name: DocumentSchemaName = Field(alias="schema")
    sample_id: str = Field(min_length=1)


class ExtractMetadata(BaseModel):
    provider: str
    latency_ms: int = Field(ge=0)
    retries: int = Field(ge=0)


class ExtractResponse(BaseModel):
    data: dict[str, Any]
    meta: ExtractMetadata


class ExtractErrorMetadata(BaseModel):
    retries: int = Field(ge=0)


class ExtractErrorResponse(BaseModel):
    error: Literal[
        "validation_failed",
        "pdf_extraction_failed",
        "image_extraction_failed",
        "ocr_unavailable",
        "provider_unavailable",
        "provider_error",
    ]
    detail: str
    meta: ExtractErrorMetadata
