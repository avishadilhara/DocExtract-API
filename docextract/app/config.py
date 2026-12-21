from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    groq_api_key: SecretStr | None = None
    groq_model: str | None = None
    openrouter_api_key: SecretStr | None = None
    openrouter_model: str | None = None
    ollama_model: str | None = None
    ollama_base_url: str = "http://localhost:11434"
    api_key: SecretStr | None = None
    max_request_size_bytes: int = Field(default=5 * 1024 * 1024, gt=0)
    max_text_characters: int = Field(default=1_000_000, gt=0)
    rate_limit_requests: int = Field(default=30, gt=0)
    rate_limit_window_seconds: int = Field(default=60, gt=0)
    trust_cloudflare_ip_header: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )