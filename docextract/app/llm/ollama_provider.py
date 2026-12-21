import httpx

from docextract.app.config import Settings
from docextract.app.llm.base import LLMProvider


class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(self, settings: Settings):
        if settings.ollama_model is None:
            raise ValueError("OLLAMA_MODEL must be configured.")

        self._model = settings.ollama_model
        self._base_url = settings.ollama_base_url.rstrip("/")

    def generate(self, prompt: str) -> str:
        response = httpx.post(
            f"{self._base_url}/api/chat",
            json={
                "model": self._model,
                "messages": [{"role": "user", "content": prompt}],
                "format": "json",
                "stream": False,
            },
            timeout=120.0,
        )
        response.raise_for_status()

        message = response.json().get("message")
        if not isinstance(message, dict):
            raise TypeError("Local Ollama returned an invalid response.")

        content = message.get("content")
        if not isinstance(content, str) or not content:
            raise ValueError("Local Ollama returned no text content.")
        return content
