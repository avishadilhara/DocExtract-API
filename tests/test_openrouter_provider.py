import httpx
import pytest
from fastapi import HTTPException

from docextract.app.api.routes import get_extractor
from docextract.app.config import Settings
from docextract.app.llm import openrouter_provider
from docextract.app.llm.base import ProviderError, ProviderUnavailableError
from docextract.app.llm.fallback import FallbackProvider
from docextract.app.llm.openrouter_provider import OpenRouterProvider

MODEL_ID = "z-ai/glm-5.3:free"


def test_generate_sends_openrouter_request_and_returns_text(monkeypatch):
    calls = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": '{"ok": true}'}}]}

    def fake_post(url, *, headers, json, timeout):
        calls.update(url=url, headers=headers, json=json, timeout=timeout)
        return FakeResponse()

    monkeypatch.setattr(openrouter_provider.httpx, "post", fake_post)
    provider = OpenRouterProvider(
        Settings(
            _env_file=None,
            openrouter_api_key="test-key",
            openrouter_model=MODEL_ID,
        )
    )

    result = provider.generate("Extract fields")

    assert result == '{"ok": true}'
    assert calls == {
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "headers": {"Authorization": "Bearer test-key"},
        "json": {
            "model": MODEL_ID,
            "messages": [{"role": "user", "content": "Extract fields"}],
            "response_format": {"type": "json_object"},
        },
        "timeout": 60.0,
    }


def test_provider_requires_openrouter_key_and_model():
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        OpenRouterProvider(Settings(_env_file=None))

    with pytest.raises(ValueError, match="OPENROUTER_MODEL"):
        OpenRouterProvider(Settings(_env_file=None, openrouter_api_key="test-key"))


@pytest.mark.parametrize("status_code", [429, 503])
def test_provider_marks_rate_limit_and_server_errors_as_unavailable(
    monkeypatch,
    status_code,
):
    request = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
    response = httpx.Response(
        status_code,
        headers={"Retry-After": "30"},
        json={
            "error": {
                "message": "Provider returned error",
                "metadata": {
                    "limit_source": "upstream_provider_shared_pool",
                    "provider_name": "ExampleProvider",
                    "provider_error_code": "overloaded",
                    "raw": "The shared provider pool is overloaded.",
                    "remedy_hint": "Retry shortly.",
                },
            }
        },
        request=request,
    )

    class FakeResponse:
        def raise_for_status(self):
            raise httpx.HTTPStatusError(
                "provider error",
                request=request,
                response=response,
            )

    monkeypatch.setattr(
        openrouter_provider.httpx,
        "post",
        lambda *args, **kwargs: FakeResponse(),
    )
    provider = OpenRouterProvider(
        Settings(
            _env_file=None,
            openrouter_api_key="test-key",
            openrouter_model=MODEL_ID,
        )
    )

    with pytest.raises(
        ProviderUnavailableError,
        match=(
            "ExampleProvider.*overloaded.*"
            "upstream_provider_shared_pool.*shared provider pool"
        ),
    ):
        provider.generate("Extract fields")


def test_provider_does_not_treat_authentication_errors_as_retryable(monkeypatch):
    request = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
    response = httpx.Response(401, request=request)

    class FakeResponse:
        def raise_for_status(self):
            raise httpx.HTTPStatusError(
                "provider error",
                request=request,
                response=response,
            )

    monkeypatch.setattr(
        openrouter_provider.httpx,
        "post",
        lambda *args, **kwargs: FakeResponse(),
    )
    provider = OpenRouterProvider(
        Settings(
            _env_file=None,
            openrouter_api_key="test-key",
            openrouter_model=MODEL_ID,
        )
    )

    with pytest.raises(ProviderError, match="HTTP 401"):
        provider.generate("Extract fields")


def test_fallback_provider_uses_openrouter_after_groq_unavailable():
    class UnavailableGroq:
        name = "groq"

        def generate(self, prompt):
            raise ProviderUnavailableError("Groq unavailable")

    class AvailableOpenRouter:
        name = "openrouter"

        def generate(self, prompt):
            return '{"ok": true}'

    provider = FallbackProvider([UnavailableGroq(), AvailableOpenRouter()])

    assert provider.generate("Extract fields") == '{"ok": true}'
    assert provider.name == "openrouter"


def test_fallback_provider_raises_if_all_providers_are_unavailable():
    class UnavailableProvider:
        name = "unavailable"

        def generate(self, prompt):
            raise ProviderUnavailableError("Unavailable")

    provider = FallbackProvider([UnavailableProvider()])

    with pytest.raises(ProviderUnavailableError, match="All configured"):
        provider.generate("Extract fields")


def test_extractor_can_use_openrouter_without_groq():
    extractor = get_extractor(
        Settings(
            _env_file=None,
            openrouter_api_key="test-key",
            openrouter_model=MODEL_ID,
        )
    )

    assert extractor.provider.name == "openrouter"


def test_extractor_prioritizes_groq_when_both_providers_are_configured():
    extractor = get_extractor(
        Settings(
            _env_file=None,
            groq_api_key="groq-test-key",
            groq_model="groq-test-model",
            openrouter_api_key="openrouter-test-key",
            openrouter_model=MODEL_ID,
        )
    )

    assert extractor.provider.name == "groq"


def test_extractor_rejects_partial_openrouter_configuration():
    with pytest.raises(HTTPException) as exc_info:
        get_extractor(
            Settings(
                _env_file=None,
                openrouter_api_key="test-key",
            )
        )

    assert exc_info.value.status_code == 503
