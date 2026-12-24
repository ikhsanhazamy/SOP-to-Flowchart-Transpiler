"""Logical Parser API endpoint (NLP Classification -> Structured Draft FlowchartIR)."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas.flowchart_ir import ParseRequest, ParseResponse

router = APIRouter(prefix="/api/v1", tags=["Logical Parser"])


@router.post("/parse", response_model=ParseResponse)
def parse_sop_logic(
    payload: ParseRequest,
    request: Request,
) -> ParseResponse:
    """Classify SOP sentences and parse them into structured logic + Draft FlowchartIR."""
    nlp_service = request.app.state.nlp_service
    logical_parser = request.app.state.logical_parser

    nlp_result = nlp_service.classify_sop(
        payload.text,
        model_backend=payload.model_backend,
    )
    parse_result = logical_parser.parse(
        nlp_result.sentences,
        title=payload.title or "Flowchart SOP",
        direction=payload.direction,
        nlp_model=nlp_result.model_name,
    )

    return ParseResponse(
        nlp_model=nlp_result.model_name,
        nlp_model_type=nlp_result.model_type,
        sentence_count=nlp_result.sentence_count,
        clauses=parse_result.clauses,
        draft_ir=parse_result.draft_ir,
        validation=parse_result.validation,
    )
