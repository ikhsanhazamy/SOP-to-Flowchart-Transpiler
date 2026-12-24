"""Application settings loaded from environment variables or .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Centralized configuration for the SOP-to-Flowchart Transpiler."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SOP-to-Flowchart Transpiler"
    app_version: str = "1.0.0"
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: list[str] = Field(default_factory=lambda: ["*"])
    frontend_dir: str = "frontend"

    # Input limits
    sop_min_chars: int = 5
    sop_max_chars: int = 20000

    # NLP Engine
    nlp_model_backend: Literal["auto", "indobert", "svm"] = "auto"
    nlp_dataset_path: str = "research/datasets/dataset_sop.csv"
    svm_model_path: str = "models/svm_tfidf/model.joblib"
    indobert_model_path: str = "models/indobert_sop"
    indobert_base_model: str = "indobenchmark/indobert-base-p1"
    preserve_logic_stopwords: bool = True

    # Ollama LLM (used starting Phase 4)
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.1"
    ollama_timeout_seconds: int = 240
    ollama_max_retries: int = 3

    def resolve_path(self, relative_or_absolute: str) -> Path:
        """Resolve a configured path relative to the repository root."""
        p = Path(relative_or_absolute)
        if p.is_absolute():
            return p
        return (PROJECT_ROOT / p).resolve()


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
