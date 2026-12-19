from types import SimpleNamespace

import pytest

from docextract.app.config import Settings
from docextract.app.llm import groq_provider
from docextract.app.llm.groq_provider import GroqProvider


def test_generate_sends_prompt_and_returns_text(monkeypatch):
    calls = {}

    class FakeCompletions:
        def create(self, *, model, messages):
            calls["model"] = model
            calls["messages"] = messages
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="Generated text")
                    )
                ]
            )

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(completions=FakeCompletions())
    )

    def fake_groq(*, api_key):
        calls["api_key"] = api_key
        return fake_client

    monkeypatch.setattr(groq_provider, "Groq", fake_groq)

    settings = Settings(
        _env_file=None,
        groq_api_key="test-key",
        groq_model="test-model",
    )
    provider = GroqProvider(settings)

    result = provider.generate("Test prompt")

    assert result == "Generated text"
    assert calls == {
        "api_key": "test-key",
        "model": "test-model",
        "messages": [{"role": "user", "content": "Test prompt"}],
    }


def test_provider_requires_groq_configuration():
    settings = Settings(_env_file=None)

    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        GroqProvider(settings)