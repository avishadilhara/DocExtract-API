from groq import Groq

from docextract.app.config import Settings
from docextract.app.llm.base import LLMProvider


class GroqProvider(LLMProvider):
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
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
        )

        content = response.choices[0].message.content
        if not content:
            raise ValueError("No content returned from Groq API.")
        return content