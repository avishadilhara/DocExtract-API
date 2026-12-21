# Synthetic evaluation samples

Generate the PDFs and matching schema-validated labels with:

```powershell
uv run python -m eval.generate_samples
```

The generator creates 24 fictional samples: 8 invoices, 8 receipts, and 8 CVs. English samples are text-based PDFs that can be processed without OCR. The Sinhala samples are UTF-8 text files so their text remains exact; the API accepts text inputs as well as PDFs.

Each label records the sample's schema, language, input filename, and expected data. Sinhala appears once in each document category.

Generated sample files are ignored by Git. Run the command above before using the evaluation set.

Run the evaluator after generating the samples:

```powershell
uv run python -m eval.eval --limit 3
uv run python -m eval.eval
```

The evaluator defaults to Groq and makes real model calls. A full run can make up to 24 extraction requests, plus retries.

To evaluate an OpenRouter model, set `OPENROUTER_API_KEY` and `OPENROUTER_MODEL`, then run:

```powershell
uv run python -m eval.eval --provider openrouter --limit 3
uv run python -m eval.eval --provider openrouter
```

To discover and compare currently free OpenRouter models that support the JSON response mode used by this app, generate the samples and run a bounded comparison:

```powershell
uv run python -m eval.eval --provider openrouter --all-free-models --limit 3
```

The comparison round-robins across document schemas, stops testing a model after a provider error, and ranks only models that complete every sample. The live catalog, provider availability, and free quotas can change. A comparison may use up to the number of discovered models multiplied by the sample limit, plus retries for invalid model output. This command does not change production provider routing.

To evaluate with a local Ollama model instead, start Ollama, make sure the model is pulled, and configure `OLLAMA_MODEL` (and optionally `OLLAMA_BASE_URL`). Then run:

```powershell
uv run python -m eval.eval --provider ollama --model gemma3:4b --limit 3
uv run python -m eval.eval --provider ollama --model gemma3:4b
```

`--model` overrides the provider's configured model; omit it to use `GROQ_MODEL`, `OPENROUTER_MODEL`, or `OLLAMA_MODEL`. Ollama evaluation does not require hosted API credentials. Local evaluation avoids API usage, though it still uses your computer's resources.
