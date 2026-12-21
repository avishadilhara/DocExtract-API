from groq import APIConnectionError, APIStatusError, Groq

from docextract.app.config import Settings
from docextract.app.llm.base import (
    LLMProvider,
    ProviderError,
    ProviderUnavailableError,
)


class GroqProvider(LLMProvider):
    name = "groq"

    def __init__(self, settings: Settings):
        api_key = settings.groq_api_key
        if api_key is None:
            raise ValueError("GROQ_API_KEY must be configured.")

        model = settings.groq_model
        if model is None or not model.strip():
            raise ValueError("GROQ_MODEL must be configured.")

        self._model = model
        self._client = Groq(api_key=api_key.get_secret_value())

    def generate(self, prompt: str) -> str:
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": "user", "content": prompt}],
            )
        except APIConnectionError as exc:
            raise ProviderUnavailableError("Groq is temporarily unavailable.") from exc
        except APIStatusError as exc:
            if exc.status_code == 429 or exc.status_code >= 500:
                raise ProviderUnavailableError(
                    "Groq is temporarily unavailable."
                ) from exc
            raise ProviderError(
                f"Groq rejected the request (HTTP {exc.status_code})."
            ) from exc

        content = response.choices[0].message.content
        if not content:
            raise ProviderError("Groq returned no text content.")
        return content