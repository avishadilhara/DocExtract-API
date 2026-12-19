import argparse
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any

from docextract.app.config import Settings
from docextract.app.llm.groq_provider import GroqProvider
from docextract.app.llm.ollama_provider import OllamaProvider
from docextract.app.schemas.extraction import DOCUMENT_SCHEMAS, DocumentSchemaName
from docextract.app.services.extractor import (
    ExtractionValidationError,
    Extractor,
)
from docextract.app.services.pdf import extract_text_from_pdf

ROOT = Path(__file__).resolve().parent
SAMPLES_DIR = ROOT / "samples"
LABELS_DIR = ROOT / "labels"
MISSING = object()


@dataclass(frozen=True)
class EvaluationCase:
    sample_id: str
    schema_name: DocumentSchemaName
    input_path: Path
    expected: dict[str, Any]


@dataclass(frozen=True)
class EvaluationResult:
    case: EvaluationCase
    actual: dict[str, Any] | None
    latency_ms: float
    retries: int
    error: str | None = None


@dataclass(frozen=True)
class FieldAccuracy:
    correct: int
    total: int

    @property
    def percentage(self) -> float:
        return self.correct / self.total * 100


@dataclass(frozen=True)
class EvaluationSummary:
    field_accuracy: dict[str, FieldAccuracy]
    correct_fields: int
    total_fields: int
    exact_documents: int
    total_documents: int
    failed_documents: int
    average_latency_ms: float
    retried_documents: int
    total_retries: int

    @property
    def overall_accuracy(self) -> float:
        return self.correct_fields / self.total_fields * 100

    @property
    def exact_document_accuracy(self) -> float:
        return self.exact_documents / self.total_documents * 100

    @property
    def retry_rate(self) -> float:
        return self.retried_documents / self.total_documents * 100


def load_cases(
    labels_dir: Path = LABELS_DIR,
    samples_dir: Path = SAMPLES_DIR,
) -> list[EvaluationCase]:
    label_paths = sorted(labels_dir.glob("*.json"))
    if not label_paths:
        raise FileNotFoundError(
            f"No evaluation labels found in {labels_dir}. "
            "Generate samples with `uv run python -m eval.generate_samples`."
        )

    cases = []
    samples_root = samples_dir.resolve()
    for label_path in label_paths:
        label = json.loads(label_path.read_text(encoding="utf-8"))
        if not isinstance(label, dict):
            raise TypeError(f"Expected a JSON object in {label_path}.")

        schema_name = label.get("schema")
        if schema_name not in DOCUMENT_SCHEMAS:
            raise ValueError(f"Unknown schema in {label_path}: {schema_name!r}")

        expected = label.get("expected")
        if not isinstance(expected, dict):
            raise TypeError(f"Missing expected object in {label_path}.")
        expected_data = DOCUMENT_SCHEMAS[schema_name].model_validate(
            expected
        ).model_dump(mode="json")

        input_file = label.get("input_file")
        if not isinstance(input_file, str) or not input_file:
            raise ValueError(f"Missing input_file in {label_path}.")
        input_path = (samples_dir / input_file).resolve()
        if samples_root not in input_path.parents:
            raise ValueError(f"Sample path escapes the samples directory: {input_file}")
        if not input_path.is_file():
            raise FileNotFoundError(
                f"Sample file not found: {input_path}. "
                "Generate samples with `uv run python -m eval.generate_samples`."
            )
        if input_path.suffix.lower() not in {".pdf", ".txt"}:
            raise ValueError(f"Unsupported sample file type: {input_path.suffix}")

        cases.append(
            EvaluationCase(
                sample_id=label_path.stem,
                schema_name=schema_name,
                input_path=input_path,
                expected=expected_data,
            )
        )
    return cases


def _read_sample_text(input_path: Path) -> str:
    if input_path.suffix.lower() == ".pdf":
        return extract_text_from_pdf(input_path)
    if input_path.suffix.lower() == ".txt":
        return input_path.read_text(encoding="utf-8").strip()
    raise ValueError(f"Unsupported sample file type: {input_path.suffix}")


def create_provider(
    provider_name: str,
    settings: Settings,
    model_name: str | None = None,
) -> GroqProvider | OllamaProvider:
    if model_name is not None:
        model_name = model_name.strip()
        if not model_name:
            raise ValueError("Model name must not be empty.")
        field_name = "groq_model" if provider_name == "groq" else "ollama_model"
        settings = settings.model_copy(update={field_name: model_name})

    if provider_name == "groq":
        return GroqProvider(settings)
    if provider_name == "ollama":
        return OllamaProvider(settings)
    raise ValueError(f"Unsupported provider: {provider_name}")


def evaluate_cases(
    cases: list[EvaluationCase],
    extractor: Extractor,
) -> list[EvaluationResult]:
    if not cases:
        raise ValueError("At least one evaluation case is required.")

    results = []
    for case in cases:
        text = _read_sample_text(case.input_path)
        start_time = perf_counter()
        try:
            extraction = extractor.extract(
                text,
                DOCUMENT_SCHEMAS[case.schema_name],
            )
        except ExtractionValidationError as exc:
            results.append(
                EvaluationResult(
                    case=case,
                    actual=None,
                    latency_ms=(perf_counter() - start_time) * 1000,
                    retries=exc.retries,
                    error=exc.detail,
                )
            )
        else:
            results.append(
                EvaluationResult(
                    case=case,
                    actual=extraction.data,
                    latency_ms=(perf_counter() - start_time) * 1000,
                    retries=extraction.retries,
                )
            )
    return results


def summarize_results(results: list[EvaluationResult]) -> EvaluationSummary:
    if not results:
        raise ValueError("At least one evaluation result is required.")

    counts: defaultdict[str, list[int]] = defaultdict(lambda: [0, 0])
    correct_fields = 0
    total_fields = 0
    exact_documents = 0

    for result in results:
        document_is_exact = result.actual is not None
        for field, expected in result.case.expected.items():
            actual = (
                result.actual.get(field, MISSING)
                if result.actual is not None
                else MISSING
            )
            is_correct = result.actual is not None and actual == expected
            field_counts = counts[f"{result.case.schema_name}.{field}"]
            field_counts[0] += int(is_correct)
            field_counts[1] += 1
            correct_fields += int(is_correct)
            total_fields += 1
            document_is_exact = document_is_exact and is_correct

        exact_documents += int(document_is_exact)

    field_accuracy = {
        field: FieldAccuracy(correct=values[0], total=values[1])
        for field, values in sorted(counts.items())
    }
    return EvaluationSummary(
        field_accuracy=field_accuracy,
        correct_fields=correct_fields,
        total_fields=total_fields,
        exact_documents=exact_documents,
        total_documents=len(results),
        failed_documents=sum(result.error is not None for result in results),
        average_latency_ms=sum(result.latency_ms for result in results) / len(results),
        retried_documents=sum(result.retries > 0 for result in results),
        total_retries=sum(result.retries for result in results),
    )


def print_report(results: list[EvaluationResult]) -> None:
    summary = summarize_results(results)

    print("Field accuracy (exact match)")
    print(f"{'Field':<28} {'Accuracy':>10} {'Correct':>12}")
    for field, accuracy in summary.field_accuracy.items():
        print(
            f"{field:<28} {accuracy.percentage:>9.1f}% "
            f"{accuracy.correct:>5}/{accuracy.total:<6}"
        )

    print(f"\nOverall field accuracy: {summary.overall_accuracy:.1f}%")
    print(
        f"Exact document accuracy: {summary.exact_document_accuracy:.1f}% "
        f"({summary.exact_documents}/{summary.total_documents})"
    )
    print(f"Average extraction latency: {summary.average_latency_ms:.0f} ms")
    print(
        f"Retry rate: {summary.retry_rate:.1f}% "
        f"({summary.retried_documents}/{summary.total_documents}); "
        f"total retries: {summary.total_retries}"
    )
    print(f"Validation failures: {summary.failed_documents}")
    for result in results:
        if result.error:
            print(f"  {result.case.sample_id}: {result.error}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate extraction on labelled samples.")
    parser.add_argument(
        "--provider",
        choices=("groq", "ollama"),
        default="groq",
        help="Model provider to evaluate (default: groq).",
    )
    parser.add_argument(
        "--model",
        help="Model name override (defaults to the model configured in the environment).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Evaluate only the first N samples (useful for a small live check).",
    )
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be greater than zero.")

    cases = load_cases()
    if args.limit is not None:
        cases = cases[: args.limit]

    settings = Settings()
    provider = create_provider(args.provider, settings, args.model)
    selected_model = args.model or (
        settings.groq_model if args.provider == "groq" else settings.ollama_model
    )
    print(f"Provider: {args.provider} ({selected_model})")
    extractor = Extractor(provider)
    results = evaluate_cases(cases, extractor)
    print_report(results)


if __name__ == "__main__":
    main()
