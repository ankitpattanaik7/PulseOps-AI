from functools import lru_cache
from pathlib import Path
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")
    database_url: str = "sqlite:///./pulseops.db"
    jwt_secret: str
    metrics_token: str = ""
    token_minutes: int = Field(default=480, ge=5, le=1440)
    cors_origins: str = "http://localhost:5173,http://localhost:8080,http://127.0.0.1:5173,http://127.0.0.1:8080"
    simulator_enabled: bool = True
    simulator_interval_seconds: int = 5
    telemetry_retention_hours: int = Field(default=24, ge=1, le=168)
    model_dir: Path = Path("artifacts")
    registration_enabled: bool = True
    bootstrap_admin_email: str = ""
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    otel_enabled: bool = False
    otel_exporter_otlp_endpoint: str = "http://otel-collector:4318/v1/traces"

    @field_validator("jwt_secret")
    @classmethod
    def secure_secret(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 characters. Run scripts/setup.ps1.")
        return value

    @field_validator("simulator_interval_seconds")
    @classmethod
    def fixed_cadence(cls, value: int) -> int:
        if value != 5:
            raise ValueError("Trained models require 5-second telemetry cadence")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
