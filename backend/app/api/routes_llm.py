"""LLM-assisted structured FlowchartIR endpoint (NLP -> Logical Parser -> Ollama Llama 3.1)."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas.llm import StructureRequest, StructureResponse

router = APIRouter(prefix="/api/v1", tags=["LLM Structuring"])


@router.post("/structure", response_model=StructureResponse)
def structure_sop_with_llm(
    payload: StructureRequest,
    request: Request,
) -> StructureResponse:
    """Run NLP Classification -> Logical Parser -> Ollama Llama 3.1 Structured JSON IR."""
    nlp_service = request.app.state.nlp_service
    logical_parser = request.app.state.logical_parser
    llm_structurer = request.app.state.llm_structurer

    title = payload.title or "Flowchart SOP"
    nlp_result = nlp_service.classify_sop(
        payload.text,
        model_backend=payload.model_backend,
    )
    parse_result = logical_parser.parse(
        nlp_result.sentences,
        title=title,
        direction=payload.direction,
        nlp_model=nlp_result.model_name,
    )

    if not payload.use_llm:
        return StructureResponse(
            nlp_model=nlp_result.model_name,
            nlp_model_type=nlp_result.model_type,
            llm_model=None,
            attempts=0,
            used_fallback=False,
            fallback_reason=None,
            repair_history=[],
            sentences=nlp_result.sentences,
            flowchart_ir=parse_result.draft_ir,
            validation=parse_result.validation,
        )

    llm_result = llm_structurer.structure(
        raw_sop_text=payload.text,
        nlp_sentences=nlp_result.sentences,
        parse_result=parse_result,
        title=title,
        direction=payload.direction,
        nlp_model=nlp_result.model_name,
        allow_fallback=payload.allow_fallback,
    )

    return StructureResponse(
        nlp_model=nlp_result.model_name,
        nlp_model_type=nlp_result.model_type,
        llm_model=llm_result.llm_model,
        attempts=llm_result.attempts,
        used_fallback=llm_result.used_fallback,
        fallback_reason=llm_result.fallback_reason,
        repair_history=llm_result.repair_history,
        sentences=nlp_result.sentences,
        flowchart_ir=llm_result.ir,
        validation=llm_result.validation,
    )
