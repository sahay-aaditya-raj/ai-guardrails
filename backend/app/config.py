"""Environment configuration. No provider credentials are sent to the browser."""

import secrets
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_ROOT / ".env", extra="ignore")

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # This local lab's explicit .env must not silently use a different inherited
        # provider key. Constructor overrides remain available for isolated tests.
        return init_settings, dotenv_settings, env_settings, file_secret_settings

    gemini_api_key: SecretStr = SecretStr("")
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    gemini_model: str = "gemini-3-flash-preview"
    openai_api_key: SecretStr = SecretStr("")
    openai_moderation_model: str = "omni-moderation-latest"
    database_path: Path = BACKEND_ROOT / "data" / "app.db"
    jwt_secret: SecretStr = Field(default_factory=lambda: SecretStr(secrets.token_urlsafe(48)))
    jwt_expiry_minutes: int = Field(default=1440, ge=1, le=10080)
    cookie_secure: bool = False
    prompt_injection_threshold: float = Field(default=0.7, ge=0, le=1)
    jailbreak_threshold: float = Field(default=0.7, ge=0, le=1)
    frontend_url: str = "http://localhost:3000"
    log_level: str = "INFO"
    provider_timeout_seconds: float = Field(default=45, ge=1, le=120)
    max_tool_rounds: int = Field(default=5, ge=1, le=8)

    @field_validator("jwt_secret")
    @classmethod
    def nonempty_secret(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if raw and len(raw) < 32:
            raise ValueError(
                "JWT_SECRET must contain at least 32 characters, or be blank for a temporary secret"
            )
        return value if raw else SecretStr(secrets.token_urlsafe(48))

    @field_validator("database_path")
    @classmethod
    def resolve_database_path(cls, value: Path) -> Path:
        return value if value.is_absolute() else BACKEND_ROOT / value
