from groq import Groq

from docextract.app.config import Settings
from docextract.app.llm.base import LLMProvider


class GroqProvider(LLMProvider):
    def __init__(self, settings: Settings):
        self._settings = settings
        self._client = Groq(
            api_key=settings.groq_api_key.get_secret_value()
        )

    def generate(self, prompt: str) -> str:
        response = self._client.chat.completions.create(
            model=self._settings.groq_model,
            messages=[{"role": "user", "content": prompt}],
        )

        content = response.choices[0].message.content
        if not content:
            raise ValueError("No content returned from Groq API.")
        return content