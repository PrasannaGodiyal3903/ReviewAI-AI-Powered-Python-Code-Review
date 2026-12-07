"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized settings for ReviewAI backend.

    Using pydantic-settings validates types at startup and keeps all
    resource limits, database URLs, and API keys out of source code.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ReviewAI API"
    app_version: str = "0.1.0"
    environment: str = "development"

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/reviewai"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Unified 50 MB ZIP upload limit (matches frontend dropzone)
    max_upload_mb: int = 50
    max_uncompressed_mb: int = 200
    max_single_file_bytes: int = 524_288
    max_total_source_bytes: int = 20_971_520
    max_zip_files: int = 1000
    max_lines_per_file: int = 15_000
    max_ast_depth: int = 200
    max_ast_nodes: int = 100_000

    openai_api_key: str = ""
    openai_base_url: str = ""
    openai_model: str = "gpt-4o-mini"
    max_ai_files_per_zip: int = 15

    # Project-specific health score weights (heuristic, not an industry standard)
    score_weight_critical: int = 15
    score_weight_high: int = 7
    score_weight_medium: int = 3
    score_weight_low: int = 1


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
