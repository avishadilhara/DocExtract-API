import httpx

from docextract.app.config import Settings
from docextract.app.llm.base import (
    LLMProvider,
    ProviderError,
    ProviderUnavailableError,
)


class OpenRouterProvider(LLMProvider):
    name = "openrouter"
    _endpoint = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(self, settings: Settings):
        api_key = settings.openrouter_api_key
        if api_key is None or not api_key.get_secret_value():
            raise ValueError("OPENROUTER_API_KEY must be configured.")

        model = settings.openrouter_model
        if model is None or not model.strip():
            raise ValueError("OPENROUTER_MODEL must be configured.")

        self._api_key = api_key.get_secret_value()
        self._model = model

    def generate(self, prompt: str) -> str:
        try:
            response = httpx.post(
                self._endpoint,
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={
                    "model": self._model,
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                },
                timeout=60.0,
            )
        except httpx.TransportError as exc:
            raise ProviderUnavailableError(
                "OpenRouter is temporarily unavailable."
            ) from exc

        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            detail = self._error_detail(exc.response)
            if status_code == 429 or status_code >= 500:
                raise ProviderUnavailableError(
                    f"OpenRouter returned HTTP {status_code}: {detail}"
                ) from exc
            raise ProviderError(
                f"OpenRouter rejected the request (HTTP {status_code}): {detail}"
            ) from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise ProviderError("OpenRouter returned invalid JSON.") from exc

        choices = payload.get("choices") if isinstance(payload, dict) else None
        if not isinstance(choices, list) or not choices:
            raise ProviderError("OpenRouter returned no completion choices.")

        first_choice = choices[0]
        message = (
            first_choice.get("message") if isinstance(first_choice, dict) else None
        )
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content:
            raise ProviderError("OpenRouter returned no text content.")
        return content

    @staticmethod
    def _error_detail(response: httpx.Response) -> str:
        try:
            payload = response.json()
        except ValueError:
            payload = None

        error = payload.get("error") if isinstance(payload, dict) else None
        message = error.get("message") if isinstance(error, dict) else None
        details = [" ".join(message.split())[:200]] if isinstance(message, str) else []
        metadata = error.get("metadata") if isinstance(error, dict) else None
        if isinstance(metadata, dict):
            for key in (
                "provider_name",
                "provider_error_code",
                "limit_source",
                "raw",
                "remedy_hint",
            ):
                value = metadata.get(key)
                if isinstance(value, str) and value.strip():
                    details.append(f"{key}: {' '.join(value.split())[:160]}")

        retry_after = response.headers.get("Retry-After")
        if retry_after:
            details.append(f"Retry after {retry_after}.")
        detail = "; ".join(details)
        return detail[:600] or "No additional error details were provided."
