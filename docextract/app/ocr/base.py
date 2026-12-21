from typing import Protocol


class OCRProviderError(Exception):
    pass


class OCRInputTooLargeError(OCRProviderError):
    pass


class OCRProvider(Protocol):
    max_pages_per_document: int | None

    def extract_text(
        self,
        content: bytes,
        *,
        filename: str,
        content_type: str,
    ) -> str: ...
