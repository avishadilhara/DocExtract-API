import httpx

from docextract.app.ocr.base import OCRInputTooLargeError, OCRProviderError

OCR_SPACE_ENDPOINT = "https://api.ocr.space/parse/image"
OCR_SPACE_MAX_FILE_BYTES = 1_000_000


class OCRSpaceProvider:
    max_pages_per_document = 3

    def __init__(
        self,
        api_key: str | None,
        *,
        engine: int = 3,
        timeout_seconds: float = 30,
    ):
        if engine not in {2, 3}:
            raise ValueError("OCR.space engine must be 2 or 3.")
        self.api_key = api_key
        self.engine = engine
        self.timeout_seconds = timeout_seconds

    def extract_text(
        self,
        content: bytes,
        *,
        filename: str,
        content_type: str,
    ) -> str:
        if not self.api_key:
            raise OCRProviderError("OCR.space is not configured.")
        if len(content) > OCR_SPACE_MAX_FILE_BYTES:
            raise OCRInputTooLargeError(
                "OCR.space accepts files up to 1 MB on the free plan."
            )

        try:
            response = httpx.post(
                OCR_SPACE_ENDPOINT,
                headers={"apikey": self.api_key},
                data={"OCREngine": str(self.engine)},
                files={"file": (filename, content, content_type)},
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            payload = response.json()
        except httpx.TimeoutException as exc:
            raise OCRProviderError("OCR.space request timed out.") from exc
        except httpx.HTTPError as exc:
            raise OCRProviderError("OCR.space request failed.") from exc
        except ValueError as exc:
            raise OCRProviderError("OCR.space returned an invalid response.") from exc

        if not isinstance(payload, dict):
            raise OCRProviderError("OCR.space returned an invalid response.")
        if payload.get("IsErroredOnProcessing"):
            raise OCRProviderError(
                "OCR.space could not process the document; check the provider quota."
            )

        parsed_results = payload.get("ParsedResults")
        if not isinstance(parsed_results, list):
            raise OCRProviderError("OCR.space returned an invalid response.")

        parsed_text = [
            result.get("ParsedText", "").strip()
            for result in parsed_results
            if isinstance(result, dict) and isinstance(result.get("ParsedText", ""), str)
        ]
        return "\n\n".join(text for text in parsed_text if text)
