from docextract.app.config import Settings


def test_settings_load_provider_environment_variables(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_MODEL", "test-model")
    monkeypatch.setenv("OLLAMA_MODEL", "test-ollama-model")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")

    settings = Settings(_env_file=None)

    assert settings.groq_api_key.get_secret_value() == "test-key"
    assert settings.groq_model == "test-model"
    assert settings.ollama_model == "test-ollama-model"
    assert settings.ollama_base_url == "http://localhost:11434"


def test_settings_can_be_created_without_groq_configuration(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.groq_api_key is None
    assert settings.groq_model is None