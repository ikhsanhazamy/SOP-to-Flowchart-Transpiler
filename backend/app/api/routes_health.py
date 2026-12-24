"""Health check endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas.health import HealthResponse

router = APIRouter(prefix="/api/v1", tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def health_check(request: Request) -> HealthResponse:
    """Return operational status of API, NLP models, and Ollama service."""
    settings = request.app.state.settings
    registry = request.app.state.nlp_registry
    ollama_client = request.app.state.ollama_client
    active_clf = registry.get_active_classifier_if_loaded()
    ollama_status = ollama_client.check_health()

    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        app_version=settings.app_version,
        nlp_model_loaded=active_clf is not None and active_clf.is_ready,
        nlp_model_name=active_clf.model_name if active_clf else None,
        nlp_model_type=active_clf.model_type if active_clf else None,
        indobert_artifact_available=registry.indobert_artifact_available,
        svm_artifact_available=registry.svm_artifact_available,
        ollama_configured_url=ollama_status.configured_url,
        ollama_configured_model=ollama_status.configured_model,
        ollama_reachable=ollama_status.reachable,
        ollama_model_available=ollama_status.model_available,
        ollama_error=ollama_status.error,
    )
