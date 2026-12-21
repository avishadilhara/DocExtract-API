from collections.abc import Sequence

from docextract.app.llm.base import LLMProvider, ProviderUnavailableError


class FallbackProvider(LLMProvider):
    def __init__(self, providers: Sequence[LLMProvider]):
        if not providers:
            raise ValueError("At least one LLM provider must be configured.")
        self._providers = tuple(providers)
        self._active_provider = self._providers[0]

    @property
    def name(self) -> str:
        return self._active_provider.name

    def generate(self, prompt: str) -> str:
        last_error: ProviderUnavailableError | None = None
        for provider in self._providers:
            try:
                result = provider.generate(prompt)
            except ProviderUnavailableError as exc:
                last_error = exc
                continue
            self._active_provider = provider
            return result

        raise ProviderUnavailableError(
            "All configured LLM providers are temporarily unavailable."
        ) from last_error
