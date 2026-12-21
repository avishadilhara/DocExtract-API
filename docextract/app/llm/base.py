from typing import Protocol


class LLMProvider(Protocol):
    name: str

    def generate(self, prompt: str) -> str: ...


class ProviderError(Exception):
    pass


class ProviderUnavailableError(ProviderError):
    pass