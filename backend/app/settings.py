"""Central local environment loading and validated, secret-safe configuration."""
import os
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from dotenv import load_dotenv
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / '.env', override=False)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra='ignore', case_sensitive=False, hide_input_in_errors=True)
    environment: Literal['development', 'production'] = 'development'
    database_url: SecretStr = SecretStr('')
    api_token: SecretStr = SecretStr('')
    nugen_api_key: SecretStr = SecretStr('')
    nugen_base_url: str = 'https://api.nugen.in'
    nugen_model: str = ''
    groq_api_key: SecretStr = SecretStr('')
    groq_model: str = ''
    gemini_api_key: SecretStr = SecretStr('')
    gemini_model: str = ''
    llm_provider: Literal['auto', 'nugen', 'groq', 'gemini', 'local'] = 'auto'
    llm_fallback_order: str = 'nugen,groq,gemini'
    llm_timeout_seconds: float = Field(30, ge=1, le=60)
    workflow_workers: int = Field(2, ge=1, le=4)
    workflow_timeout_seconds: int = Field(180, ge=10, le=600)
    approval_users: SecretStr = SecretStr('{}')
    workflow_checkpoint_url: SecretStr = SecretStr('')

    @field_validator('nugen_base_url')
    @classmethod
    def verified_nugen_origin(cls, value):
        parsed = urlsplit(value)
        if parsed.scheme != 'https' or parsed.hostname != 'api.nugen.in' or parsed.username or parsed.query or parsed.fragment or parsed.port not in (None,443) or parsed.path.rstrip('/'):
            raise ValueError('NUGEN_BASE_URL must be the documented https://api.nugen.in origin.')
        return value.rstrip('/')

    @model_validator(mode='after')
    def production_requirements(self):
        if self.environment == 'production':
            if not self.database_url.get_secret_value().startswith(('postgresql', 'postgres:')):
                raise ValueError('Production requires PostgreSQL/PostGIS.')
            if not self.api_token.get_secret_value() or self.approval_users.get_secret_value() == '{}':
                raise ValueError('Production requires API_TOKEN and named APPROVAL_USERS credentials.')
            if not self.workflow_checkpoint_url.get_secret_value().startswith('postgres'):
                raise ValueError('Production requires PostgreSQL workflow checkpoints.')
        return self


def get_settings() -> Settings:
    # Read process overrides dynamically, preserving test isolation and explicit local settings.
    return Settings()


def env(name: str, default=None):
    """Compatibility accessor while scientific services retain their existing options."""
    return os.getenv(name, default)


def redact(text: str) -> str:
    for name, value in os.environ.items():
        if value and len(value) >= 6 and any(part in name.upper() for part in ('KEY', 'TOKEN', 'SECRET', 'PASSWORD')):
            text = text.replace(value, '[REDACTED]')
    return text
