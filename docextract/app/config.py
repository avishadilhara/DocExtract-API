from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    groq_api_key: SecretStr | None = None
    groq_model: str | None = None
    openrouter_api_key: SecretStr | None = None
    openrouter_model: str | None = None
    ollama_model: str | None = None
    ollama_base_url: str = "http://localhost:11434"
    ocr_provider: Literal["tesseract", "ocr_space"] = "tesseract"
    ocr_space_api_key: SecretStr | None = None
    ocr_space_engine: int = Field(default=3, ge=2, le=3)
    api_key: SecretStr | None = None
    max_request_size_bytes: int = Field(default=5 * 1024 * 1024, gt=0)
    max_text_characters: int = Field(default=1_000_000, gt=0)
    rate_limit_requests: int = Field(default=30, gt=0)
    rate_limit_window_seconds: int = Field(default=60, gt=0)
    demo_rate_limit_requests: int = Field(default=3, gt=0)
    demo_rate_limit_window_seconds: int = Field(default=3600, gt=0)
    demo_cors_origins: str = ""
    trust_cloudflare_ip_header: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )

    @field_validator("ocr_space_engine")
    @classmethod
    def validate_ocr_space_engine(cls, value: int) -> int:
        if value not in {2, 3}:
            raise ValueError("OCR_SPACE_ENGINE must be 2 or 3.")
        return value

    @field_validator("demo_cors_origins")
    @classmethod
    def validate_demo_cors_origins(cls, value: str) -> str:
        for origin in value.split(","):
            origin = origin.strip()
            if not origin:
                continue
            parsed_origin = urlsplit(origin)
            if (
                origin == "*"
                or parsed_origin.scheme not in {"http", "https"}
                or not parsed_origin.netloc
                or parsed_origin.path
                or parsed_origin.query
                or parsed_origin.fragment
            ):
                raise ValueError(
                    "DEMO_CORS_ORIGINS must contain exact HTTP(S) origins."
                )
        return value

    @property
    def demo_allowed_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.demo_cors_origins.split(",")
            if origin.strip()
        ]