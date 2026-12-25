"""12-Factor App settings loaded from environment variables."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict

from shared_schemas import FourierConvention, LogBase, SphericalConvention


class Settings(BaseSettings):
    """Runtime configuration for API and worker services."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    redis_url: str = "redis://redis:6379/0"

    # Default notation conventions (Decision 1A)
    default_log_base: LogBase = "ln"
    default_fourier_convention: FourierConvention = "physics_angular"
    default_spherical_convention: SphericalConvention = "iso_physics"

    # Worker pool limits (Decision 5A)
    fast_timeout_sec: int = 10
    heavy_timeout_sec: int = 30
    fast_mem_limit_mb: int = 512
    heavy_mem_limit_mb: int = 1024

    # Parser / SecurityGuard limits
    max_latex_length: int = 4000
    max_ast_depth: int = 32
    max_unique_symbols: int = 16
    max_matrix_size: int = 8

    # Missing-rule telemetry path (Decision 3A)
    telemetry_log_path: str = "/tmp/missing_rules.jsonl"  # noqa: S108


def get_settings() -> Settings:
    return Settings()
