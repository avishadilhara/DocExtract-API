import json
from typing import Any

from pydantic import BaseModel, ValidationError

from docextract.app.llm.base import LLMProvider


class ExtractionValidationError(Exception):
    def __init__(self, detail: str, retries: int):
        super().__init__(detail)
        self.detail = detail
        self.retries = retries


class ExtractionResult(BaseModel):
    data: dict[str, Any]
    retries: int
    provider: str


class Extractor:
    def __init__(self, provider: LLMProvider):
        self.provider = provider

    def build_prompt(
        self,
        text: str,
        document_model: type[BaseModel],
    ) -> str:
        schema = document_model.model_json_schema()

        return (
            "Extract the document fields as JSON.\n"
            "Return only a valid JSON object with no Markdown formatting.\n\n"
            f"JSON schema:\n{json.dumps(schema)}\n\n"
            f"Document text:\n{text}"
        )

    def parse_and_validate(
        self,
        output: str,
        document_model: type[BaseModel],
    ) -> dict[str, Any]:
        parsed = json.loads(output)
        validated = document_model.model_validate(parsed)
        return validated.model_dump(mode="json")

    def extract(
        self,
        text: str,
        document_model: type[BaseModel],
    ) -> ExtractionResult:
        prompt = self.build_prompt(text, document_model)

        for retries in (0, 1):
            try:
                output = self.provider.generate(prompt)
                data = self.parse_and_validate(output, document_model)
                return ExtractionResult(
                    data=data,
                    retries=retries,
                    provider=self.provider.name,
                )
            except (json.JSONDecodeError, ValidationError) as exc:
                if retries == 1:
                    raise ExtractionValidationError(
                        detail=str(exc),
                        retries=1,
                    ) from exc

                prompt += (
                    "\n\nThe previous response was invalid:\n"
                    f"{exc}\n\n"
                    "Correct the entire response and return only a valid JSON "
                    "object with no Markdown formatting."
                )
