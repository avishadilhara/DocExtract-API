import argparse
from pathlib import Path
from time import perf_counter

import pymupdf as fitz

from docextract.app.config import Settings
from docextract.app.ocr.base import OCRProviderError
from docextract.app.ocr.ocr_space_provider import OCRSpaceProvider
from docextract.app.services.pdf import extract_text_from_pdf

SAMPLES_DIR = Path(__file__).resolve().parent / "samples"
DEFAULT_SAMPLE_IDS = (
    "invoice-001",
    "invoice-002",
    "receipt-001",
    "receipt-002",
    "cv-001",
    "cv-002",
)


def _render_pdf_pages(pdf_path: Path) -> list[bytes]:
    with fitz.open(pdf_path) as document:
        return [
            page.get_pixmap(
                matrix=fitz.Matrix(300 / 72, 300 / 72),
                colorspace=fitz.csGRAY,
                alpha=False,
            ).tobytes("png")
            for page in document
        ]


def _normalized_text(text: str) -> str:
    return " ".join(text.split()).casefold()


def _character_error_rate(reference: str, actual: str) -> float:
    reference = _normalized_text(reference)
    actual = _normalized_text(actual)
    if not reference:
        return 0.0 if not actual else 1.0

    previous_row = list(range(len(actual) + 1))
    for reference_index, reference_character in enumerate(reference, start=1):
        current_row = [reference_index]
        for actual_index, actual_character in enumerate(actual, start=1):
            current_row.append(
                min(
                    current_row[-1] + 1,
                    previous_row[actual_index] + 1,
                    previous_row[actual_index - 1]
                    + (reference_character != actual_character),
                )
            )
        previous_row = current_row
    return previous_row[-1] / len(reference)


def compare_ocr_engines(sample_ids: tuple[str, ...], api_key: str) -> None:
    if not sample_ids:
        raise ValueError("Provide at least one sample ID.")

    for engine in (2, 3):
        results: list[tuple[float, float, bool]] = []
        provider = OCRSpaceProvider(api_key, engine=engine)
        print(f"\nOCR.space Engine {engine}")
        for sample_id in sample_ids:
            pdf_path = SAMPLES_DIR / f"{sample_id}.pdf"
            if not pdf_path.is_file():
                raise FileNotFoundError(
                    f"Missing {pdf_path}; generate the evaluation samples first."
                )

            expected_text = extract_text_from_pdf(
                pdf_path,
                ocr_scanned_pages=False,
            )
            started_at = perf_counter()
            try:
                page_texts = [
                    provider.extract_text(
                        page_bytes,
                        filename=f"{sample_id}-page-{page_number}.png",
                        content_type="image/png",
                    )
                    for page_number, page_bytes in enumerate(
                        _render_pdf_pages(pdf_path),
                        start=1,
                    )
                ]
            except OCRProviderError as exc:
                elapsed_seconds = perf_counter() - started_at
                print(
                    f"{sample_id}: failed after {elapsed_seconds:.2f}s "
                    f"({exc})"
                )
                continue

            elapsed_seconds = perf_counter() - started_at
            actual_text = "\n".join(page_texts)
            exact = _normalized_text(expected_text) == _normalized_text(actual_text)
            error_rate = _character_error_rate(expected_text, actual_text)
            results.append((elapsed_seconds, error_rate, exact))
            print(
                f"{sample_id}: {elapsed_seconds:.2f}s, "
                f"CER {error_rate:.1%}, exact text {'yes' if exact else 'no'}"
            )

        if results:
            average_latency = sum(result[0] for result in results) / len(results)
            average_error_rate = sum(result[1] for result in results) / len(results)
            exact_count = sum(result[2] for result in results)
            print(
                f"Summary: {len(results)}/{len(sample_ids)} succeeded; "
                f"{exact_count}/{len(results)} exact text; "
                f"mean CER {average_error_rate:.1%}; "
                f"mean latency {average_latency:.2f}s."
            )
        else:
            print(f"Summary: 0/{len(sample_ids)} succeeded.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare OCR.space Engines 2 and 3 on synthetic English PDFs."
    )
    parser.add_argument(
        "--sample-ids",
        nargs="+",
        default=DEFAULT_SAMPLE_IDS,
        help="PDF sample IDs (default: six English invoice, receipt, and CV samples).",
    )
    arguments = parser.parse_args()

    settings = Settings()
    api_key = (
        settings.ocr_space_api_key.get_secret_value()
        if settings.ocr_space_api_key
        else None
    )
    if not api_key:
        parser.error("Set OCR_SPACE_API_KEY in the environment or .env file.")

    compare_ocr_engines(tuple(arguments.sample_ids), api_key)


if __name__ == "__main__":
    main()
