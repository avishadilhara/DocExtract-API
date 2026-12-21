import pytest
from pydantic import ValidationError

from docextract.app.config import Settings


def test_settings_load_provider_environment_variables(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_MODEL", "test-model")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "z-ai/glm-5.3:free")
    monkeypatch.setenv("OLLAMA_MODEL", "test-ollama-model")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")

    settings = Settings(_env_file=None)

    assert settings.groq_api_key.get_secret_value() == "test-key"
    assert settings.groq_model == "test-model"
    assert settings.openrouter_api_key.get_secret_value() == "test-openrouter-key"
    assert settings.openrouter_model == "z-ai/glm-5.3:free"
    assert settings.ollama_model == "test-ollama-model"
    assert settings.ollama_base_url == "http://localhost:11434"


def test_settings_load_hardening_environment_variables(monkeypatch):
    monkeypatch.setenv("API_KEY", "test-api-key")
    monkeypatch.setenv("MAX_REQUEST_SIZE_BYTES", "4096")
    monkeypatch.setenv("MAX_TEXT_CHARACTERS", "2048")
    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "12")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "30")
    monkeypatch.setenv("DEMO_RATE_LIMIT_REQUESTS", "5")
    monkeypatch.setenv("DEMO_RATE_LIMIT_WINDOW_SECONDS", "120")
    monkeypatch.setenv(
        "DEMO_CORS_ORIGINS",
        "https://hub.example, https://preview.example",
    )
    monkeypatch.setenv("TRUST_CLOUDFLARE_IP_HEADER", "true")

    settings = Settings(_env_file=None)

    assert settings.api_key.get_secret_value() == "test-api-key"
    assert settings.max_request_size_bytes == 4096
    assert settings.max_text_characters == 2048
    assert settings.rate_limit_requests == 12
    assert settings.rate_limit_window_seconds == 30
    assert settings.demo_rate_limit_requests == 5
    assert settings.demo_rate_limit_window_seconds == 120
    assert settings.demo_allowed_origins == [
        "https://hub.example",
        "https://preview.example",
    ]
    assert settings.trust_cloudflare_ip_header is True


def test_settings_loads_ocr_environment_variables(monkeypatch):
    monkeypatch.setenv("OCR_PROVIDER", "ocr_space")
    monkeypatch.setenv("OCR_SPACE_API_KEY", "test-ocr-key")
    monkeypatch.setenv("OCR_SPACE_ENGINE", "3")

    settings = Settings(_env_file=None)

    assert settings.ocr_provider == "ocr_space"
    assert settings.ocr_space_api_key.get_secret_value() == "test-ocr-key"
    assert settings.ocr_space_engine == 3


def test_settings_rejects_unsupported_ocr_provider(monkeypatch):
    monkeypatch.setenv("OCR_PROVIDER", "unknown")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize(
    "origins",
    ["*", "https://hub.example/path", "ftp://hub.example"],
)
def test_settings_rejects_non_exact_demo_cors_origins(origins):
    with pytest.raises(ValidationError, match="exact HTTP"):
        Settings(demo_cors_origins=origins, _env_file=None)


@pytest.mark.parametrize("engine", [1, 4])
def test_settings_rejects_unsupported_ocr_space_engine(engine):
    with pytest.raises(ValidationError):
        Settings(ocr_space_engine=engine, _env_file=None)


def test_settings_use_hardening_defaults_when_unconfigured(monkeypatch):
    for name in (
        "API_KEY",
        "MAX_REQUEST_SIZE_BYTES",
        "MAX_TEXT_CHARACTERS",
        "RATE_LIMIT_REQUESTS",
        "RATE_LIMIT_WINDOW_SECONDS",
        "DEMO_RATE_LIMIT_REQUESTS",
        "DEMO_RATE_LIMIT_WINDOW_SECONDS",
        "TRUST_CLOUDFLARE_IP_HEADER",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = Settings(_env_file=None)

    assert settings.api_key is None
    assert settings.max_request_size_bytes == 5 * 1024 * 1024
    assert settings.max_text_characters == 1_000_000
    assert settings.rate_limit_requests == 30
    assert settings.rate_limit_window_seconds == 60
    assert settings.demo_rate_limit_requests == 3
    assert settings.demo_rate_limit_window_seconds == 3600
    assert settings.demo_allowed_origins == []
    assert settings.trust_cloudflare_ip_header is False


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("MAX_REQUEST_SIZE_BYTES", "0"),
        ("MAX_TEXT_CHARACTERS", "0"),
        ("RATE_LIMIT_REQUESTS", "0"),
        ("RATE_LIMIT_WINDOW_SECONDS", "0"),
        ("DEMO_RATE_LIMIT_REQUESTS", "0"),
        ("DEMO_RATE_LIMIT_WINDOW_SECONDS", "0"),
    ],
)
def test_settings_reject_non_positive_hardening_limits(monkeypatch, name, value):
    monkeypatch.setenv(name, value)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_can_be_created_without_groq_configuration(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.groq_api_key is None
    assert settings.groq_model is None
    assert settings.openrouter_api_key is None
    assert settings.openrouter_model is None