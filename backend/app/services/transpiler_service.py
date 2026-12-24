"""End-to-end orchestration service: SOP Text -> NLP -> Logical Parser -> LLM -> Mermaid."""

from __future__ import annotations

from time import perf_counter

from app.llm.structurer import LLMSOPStructurer
from app.mermaid.generator import MermaidGenerator
from app.mermaid.validator import MermaidSyntaxValidator
from app.parser.graph_validator import FlowchartIRValidator
from app.parser.logical_parser import SOPLogicalParser
from app.schemas.flowchart_ir import FlowDirection, FlowchartIR
from app.schemas.mermaid import (
    GenerationMode,
    RenderFromIRResponse,
    TranspileRequest,
    TranspileResponse,
)
from app.services.nlp_service import NLPClassificationService


class TranspilerService:
    """Coordinates all stages of the SOP-to-Flowchart Transpiler pipeline."""

    def __init__(
        self,
        *,
        nlp_service: NLPClassificationService,
        logical_parser: SOPLogicalParser,
        llm_structurer: LLMSOPStructurer,
        graph_validator: FlowchartIRValidator | None = None,
        mermaid_generator: MermaidGenerator | None = None,
        mermaid_validator: MermaidSyntaxValidator | None = None,
    ) -> None:
        self.nlp_service = nlp_service
        self.logical_parser = logical_parser
        self.llm_structurer = llm_structurer
        self.graph_validator = graph_validator or FlowchartIRValidator()
        self.mermaid_validator = mermaid_validator or MermaidSyntaxValidator()
        self.mermaid_generator = mermaid_generator or MermaidGenerator(
            graph_validator=self.graph_validator,
            syntax_validator=self.mermaid_validator,
        )

    def transpile(self, request: TranspileRequest) -> TranspileResponse:
        """Execute full NLP -> Logical Parser -> (Optional LLM) -> Validator -> Mermaid pipeline."""
        total_start = perf_counter()
        title = (request.title or "Flowchart SOP").strip() or "Flowchart SOP"
        warnings: list[str] = []

        # 1. NLP Preprocessing + 3-Class Classification
        t0 = perf_counter()
        nlp_result = self.nlp_service.classify_sop(
            request.text,
            model_backend=request.model_backend,
        )
        nlp_ms = round((perf_counter() - t0) * 1000, 2)

        # 2. Logical Parser (Draft IR + Initial Structural Validation)
        t1 = perf_counter()
        parse_result = self.logical_parser.parse(
            nlp_result.sentences,
            title=title,
            direction=request.direction,
            nlp_model=nlp_result.model_name,
        )
        parser_ms = round((perf_counter() - t1) * 1000, 2)

        # 3. Optional LLM Refinement (Ollama Llama 3.1) with Retry & Repair
        t2 = perf_counter()
        llm_model: str | None = None
        attempts = 0
        used_fallback = False
        fallback_reason: str | None = None
        repair_history: list[str] = []
        generation_mode: GenerationMode

        if request.use_llm:
            llm_result = self.llm_structurer.structure(
                raw_sop_text=request.text,
                nlp_sentences=nlp_result.sentences,
                parse_result=parse_result,
                title=title,
                direction=request.direction,
                nlp_model=nlp_result.model_name,
                allow_fallback=request.allow_fallback,
            )
            final_ir = llm_result.ir
            graph_validation = llm_result.validation
            llm_model = llm_result.llm_model
            attempts = llm_result.attempts
            used_fallback = llm_result.used_fallback
            fallback_reason = llm_result.fallback_reason
            repair_history = llm_result.repair_history
            generation_mode = (
                "deterministic_fallback" if used_fallback else "hybrid_llm"
            )
            if used_fallback and fallback_reason:
                warnings.append(
                    f"Mode fallback deterministik aktif ({fallback_reason})."
                )
        else:
            final_ir = parse_result.draft_ir
            graph_validation = parse_result.validation
            generation_mode = "logical_parser"

        llm_ms = round((perf_counter() - t2) * 1000, 2)

        # Collect any non-fatal graph validation warnings
        for w in graph_validation.warnings:
            warnings.append(w.message)

        # 4. Mermaid Generation & Syntax Validation
        t3 = perf_counter()
        mermaid_code, mermaid_validation = self.mermaid_generator.generate(
            final_ir,
            direction=request.direction,
            validate_graph=True,
            validate_syntax=True,
        )
        mermaid_ms = round((perf_counter() - t3) * 1000, 2)
        total_ms = round((perf_counter() - total_start) * 1000, 2)

        for mw in mermaid_validation.warnings:
            warnings.append(mw.message)

        return TranspileResponse(
            nlp_model=nlp_result.model_name,
            nlp_model_type=nlp_result.model_type,
            llm_model=llm_model,
            generation_mode=generation_mode,
            attempts=attempts,
            used_fallback=used_fallback,
            fallback_reason=fallback_reason,
            repair_history=repair_history,
            warnings=warnings,
            timings_ms={
                "nlp_ms": nlp_ms,
                "parser_ms": parser_ms,
                "llm_ms": llm_ms,
                "mermaid_ms": mermaid_ms,
                "total_ms": total_ms,
            },
            sentences=nlp_result.sentences,
            clauses=parse_result.clauses,
            flowchart_ir=final_ir,
            graph_validation=graph_validation,
            mermaid_code=mermaid_code,
            mermaid_validation=mermaid_validation,
        )

    def render_from_ir(
        self,
        flowchart_ir: FlowchartIR,
        *,
        direction: FlowDirection | None = None,
    ) -> RenderFromIRResponse:
        """Validate an edited FlowchartIR and re-render Mermaid syntax without calling LLM."""
        resolved_direction: FlowDirection = direction or flowchart_ir.metadata.direction
        updated_ir = flowchart_ir.model_copy(
            update={
                "metadata": flowchart_ir.metadata.model_copy(
                    update={"direction": resolved_direction}
                )
            }
        )
        graph_validation = self.graph_validator.assert_valid(updated_ir)
        mermaid_code, mermaid_validation = self.mermaid_generator.generate(
            updated_ir,
            direction=resolved_direction,
            validate_graph=False,
            validate_syntax=True,
        )
        return RenderFromIRResponse(
            mermaid_code=mermaid_code,
            direction=resolved_direction,
            flowchart_ir=updated_ir,
            graph_validation=graph_validation,
            mermaid_validation=mermaid_validation,
        )
