from types import SimpleNamespace

import pytest

from docextract.app.config import Settings
from docextract.app.llm import ollama_provider
from docextract.app.llm.ollama_provider import OllamaProvider


def test_generate_sends_local_request_and_returns_text(monkeypatch):
    calls = {}

    def fake_post(url, *, json, timeout):
        calls.update(
            url=url,
            json=json,
            timeout=timeout,
        )
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"message": {"content": "Generated text"}},
        )

    monkeypatch.setattr(ollama_provider.httpx, "post", fake_post)
    settings = Settings(
        _env_file=None,
        groq_api_key="test-groq-key",
        groq_model="test-groq-model",
        ollama_model="test-ollama-model",
        ollama_base_url="http://localhost:11434/",
    )
    provider = OllamaProvider(settings)

    result = provider.generate("Test prompt")

    assert result == "Generated text"
    assert calls == {
        "url": "http://localhost:11434/api/chat",
        "json": {
            "model": "test-ollama-model",
            "messages": [{"role": "user", "content": "Test prompt"}],
            "format": "json",
            "stream": False,
        },
        "timeout": 120.0,
    }


def test_provider_requires_ollama_model(monkeypatch):
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    settings = Settings(
        _env_file=None,
        groq_api_key="test-groq-key",
        groq_model="test-groq-model",
    )

    with pytest.raises(ValueError, match="OLLAMA_MODEL"):
        OllamaProvider(settings)
