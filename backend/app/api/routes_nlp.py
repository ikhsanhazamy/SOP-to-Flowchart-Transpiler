"""NLP classification API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas.nlp import NLPClassifyRequest, NLPClassifyResponse

router = APIRouter(prefix="/api/v1", tags=["NLP Classification"])


@router.post("/classify", response_model=NLPClassifyResponse)
@router.post("/nlp/classify", response_model=NLPClassifyResponse, include_in_schema=False)
def classify_sop_text(
    payload: NLPClassifyRequest,
    request: Request,
) -> NLPClassifyResponse:
    """Preprocess and classify Indonesian SOP sentences into Tindakan/Kondisi/Informasi."""
    service = request.app.state.nlp_service
    return service.classify_sop(
        payload.text,
        model_backend=payload.model_backend,
    )
