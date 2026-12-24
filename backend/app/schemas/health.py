"""Health check response schemas."""

from __future__ import annotations

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """System health status across API, NLP models, and live Ollama daemon."""

    status: str
    app_name: str
    app_version: str
    nlp_model_loaded: bool
    nlp_model_name: str | None
    nlp_model_type: str | None
    indobert_artifact_available: bool
    svm_artifact_available: bool
    ollama_configured_url: str
    ollama_configured_model: str
    ollama_reachable: bool
    ollama_model_available: bool
    ollama_error: str | None = None
