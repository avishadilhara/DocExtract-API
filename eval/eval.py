import argparse
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any

import httpx

from docextract.app.config import Settings
from docextract.app.llm.base import ProviderError
from docextract.app.llm.groq_provider import GroqProvider
from docextract.app.llm.ollama_provider import OllamaProvider
from docextract.app.llm.openrouter_provider import OpenRouterProvider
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
OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"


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


@dataclass(frozen=True)
class FreeModelEvaluation:
    model_name: str
    results: list[EvaluationResult]
    provider_error: str | None = None


def discover_free_openrouter_models() -> list[str]:
    try:
        response = httpx.get(OPENROUTER_MODELS_URL, timeout=20.0)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise RuntimeError("Could not retrieve the OpenRouter model catalog.") from exc

    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("OpenRouter returned invalid model-catalog JSON.") from exc

    models = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(models, list):
        raise TypeError("OpenRouter returned an invalid model catalog.")

    free_models = set()
    for model in models:
        if not isinstance(model, dict):
            continue
        model_id = model.get("id")
        pricing = model.get("pricing")
        supported_parameters = model.get("supported_parameters")
        if (
            not isinstance(model_id, str)
            or not model_id.endswith(":free")
            or not isinstance(pricing, dict)
            or not isinstance(supported_parameters, list)
            or "response_format" not in supported_parameters
        ):
            continue
        try:
            prompt_price = float(pricing["prompt"])
            completion_price = float(pricing["completion"])
        except (KeyError, TypeError, ValueError):
            continue
        if prompt_price == 0 and completion_price == 0:
            free_models.add(model_id)

    if not free_models:
        raise RuntimeError(
            "No free OpenRouter models currently support JSON response format."
        )
    return sorted(free_models)


def select_balanced_cases(
    cases: list[EvaluationCase],
    limit: int,
) -> list[EvaluationCase]:
    if limit < 1:
        raise ValueError("The evaluation sample limit must be greater than zero.")

    cases_by_schema: defaultdict[str, list[EvaluationCase]] = defaultdict(list)
    for case in cases:
        cases_by_schema[str(case.schema_name)].append(case)

    selected = []
    while len(selected) < limit:
        added_case = False
        for schema_cases in cases_by_schema.values():
            if schema_cases and len(selected) < limit:
                selected.append(schema_cases.pop(0))
                added_case = True
        if not added_case:
            break
    return selected


def evaluate_free_openrouter_models(
    cases: list[EvaluationCase],
    settings: Settings,
    model_names: list[str],
) -> list[FreeModelEvaluation]:
    evaluations = []
    for model_name in model_names:
        provider = create_provider("openrouter", settings, model_name)
        extractor = Extractor(provider)
        results = []
        provider_error = None
        for case in cases:
            try:
                results.extend(evaluate_cases([case], extractor))
            except ProviderError as exc:
                provider_error = str(exc)
                break
        evaluations.append(
            FreeModelEvaluation(
                model_name=model_name,
                results=results,
                provider_error=provider_error,
            )
        )
    return evaluations


def print_free_model_report(
    evaluations: list[FreeModelEvaluation],
    sample_count: int,
) -> None:
    print("\nFree OpenRouter model results")
    print(
        f"{'Model':<48} {'Status':<14} {'Field accuracy':>15} "
        f"{'Exact docs':>12} {'Avg ms':>9} {'Samples':>9}"
    )
    summaries = {}
    for evaluation in evaluations:
        summary = summarize_results(evaluation.results) if evaluation.results else None
        if summary:
            summaries[evaluation.model_name] = summary
        if evaluation.provider_error:
            status = "unavailable" if not evaluation.results else "partial"
        else:
            status = "tested"
        field_accuracy = f"{summary.overall_accuracy:.1f}%" if summary else "n/a"
        exact_documents = (
            f"{summary.exact_documents}/{summary.total_documents}" if summary else "n/a"
        )
        average_latency = f"{summary.average_latency_ms:.0f}" if summary else "n/a"
        sample_progress = f"{len(evaluation.results)}/{sample_count}"
        print(
            f"{evaluation.model_name:<48} {status:<14} "
            f"{field_accuracy:>15} {exact_documents:>12} {average_latency:>9} "
            f"{sample_progress:>9}"
        )
        if evaluation.provider_error:
            print(f"  Provider error: {evaluation.provider_error}")
        if summary:
            for result in evaluation.results:
                if result.error:
                    print(f"  {result.case.sample_id}: {result.error}")

    completed = [
        evaluation
        for evaluation in evaluations
        if evaluation.provider_error is None and len(evaluation.results) == sample_count
    ]
    if not completed:
        print(
            "\nNo model completed every sample, so there is no fair accuracy ranking."
        )
        return

    ranked = sorted(
        completed,
        key=lambda evaluation: (
            -summaries[evaluation.model_name].exact_document_accuracy,
            -summaries[evaluation.model_name].overall_accuracy,
            summaries[evaluation.model_name].average_latency_ms,
        ),
    )
    print("\nRanking of models that completed every sample:")
    for rank, evaluation in enumerate(ranked, start=1):
        summary = summaries[evaluation.model_name]
        print(
            f"{rank}. {evaluation.model_name}: "
            f"{summary.exact_document_accuracy:.1f}% exact documents, "
            f"{summary.overall_accuracy:.1f}% field accuracy"
        )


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
        expected_data = (
            DOCUMENT_SCHEMAS[schema_name]
            .model_validate(expected)
            .model_dump(mode="json")
        )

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
) -> GroqProvider | OllamaProvider | OpenRouterProvider:
    if model_name is not None:
        model_name = model_name.strip()
        if not model_name:
            raise ValueError("Model name must not be empty.")
        model_fields = {
            "groq": "groq_model",
            "ollama": "ollama_model",
            "openrouter": "openrouter_model",
        }
        field_name = model_fields.get(provider_name)
        if field_name is None:
            raise ValueError(f"Unsupported provider: {provider_name}")
        settings = settings.model_copy(update={field_name: model_name})

    if provider_name == "groq":
        return GroqProvider(settings)
    if provider_name == "ollama":
        return OllamaProvider(settings)
    if provider_name == "openrouter":
        return OpenRouterProvider(settings)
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
    parser = argparse.ArgumentParser(
        description="Evaluate extraction on labelled samples."
    )
    parser.add_argument(
        "--provider",
        choices=("groq", "ollama", "openrouter"),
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
    parser.add_argument(
        "--all-free-models",
        action="store_true",
        help=(
            "Discover and benchmark free OpenRouter models supporting JSON mode; "
            "requires --limit."
        ),
    )
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be greater than zero.")
    if args.all_free_models and args.provider != "openrouter":
        parser.error("--all-free-models can only be used with --provider openrouter.")
    if args.all_free_models and args.limit is None:
        parser.error("--all-free-models requires --limit to bound free API usage.")
    if args.all_free_models and args.model is not None:
        parser.error("--model cannot be combined with --all-free-models.")

    cases = load_cases()
    if args.limit is not None and not args.all_free_models:
        cases = cases[: args.limit]

    settings = Settings()
    if args.all_free_models:
        if (
            settings.openrouter_api_key is None
            or not settings.openrouter_api_key.get_secret_value()
        ):
            parser.error("--all-free-models requires OPENROUTER_API_KEY.")
        cases = select_balanced_cases(cases, args.limit)
        model_names = discover_free_openrouter_models()
        print(
            f"Discovered {len(model_names)} free OpenRouter models "
            f"supporting JSON mode."
        )
        print(
            f"Testing {len(cases)} balanced samples per model; "
            "provider errors stop testing that model."
        )
        evaluations = evaluate_free_openrouter_models(
            cases,
            settings,
            model_names,
        )
        print_free_model_report(evaluations, len(cases))
        return

    provider = create_provider(args.provider, settings, args.model)
    model_fields = {
        "groq": settings.groq_model,
        "ollama": settings.ollama_model,
        "openrouter": settings.openrouter_model,
    }
    selected_model = args.model or model_fields[args.provider]
    print(f"Provider: {args.provider} ({selected_model})")
    extractor = Extractor(provider)
    results = evaluate_cases(cases, extractor)
    print_report(results)


if __name__ == "__main__":
    main()
