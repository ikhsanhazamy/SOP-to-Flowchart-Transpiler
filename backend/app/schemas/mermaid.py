"""Pydantic schemas for Mermaid generation, syntax validation, and end-to-end transpilation."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.flowchart_ir import (
    FlowDirection,
    FlowchartIR,
    GraphValidationReport,
    ParsedClause,
)
from app.schemas.nlp import SentenceClassification

GenerationMode = Literal["hybrid_llm", "logical_parser", "deterministic_fallback"]


class MermaidValidationIssue(BaseModel):
    """Single syntax error or warning detected in Mermaid flowchart code."""

    code: str
    severity: Literal["error", "warning"] = "error"
    message: str
    line: int | None = Field(default=None, ge=1)


class MermaidValidationReport(BaseModel):
    """Structured report returned by MermaidSyntaxValidator."""

    valid: bool
    direction: str | None = None
    node_count: int = 0
    edge_count: int = 0
    errors: list[MermaidValidationIssue] = Field(default_factory=list)
    warnings: list[MermaidValidationIssue] = Field(default_factory=list)


class RenderFromIRRequest(BaseModel):
    """Request payload for rendering Mermaid code directly from an edited FlowchartIR."""

    flowchart_ir: FlowchartIR
    direction: FlowDirection | None = Field(
        default=None,
        description="Arah opsional (TD/LR/TB/RL) untuk menimpa metadata.direction.",
    )


class RenderFromIRResponse(BaseModel):
    """Response payload for /api/v1/mermaid/render-from-ir."""

    mermaid_code: str
    direction: FlowDirection
    flowchart_ir: FlowchartIR
    graph_validation: GraphValidationReport
    mermaid_validation: MermaidValidationReport


class ValidateMermaidRequest(BaseModel):
    """Request payload for validating user-edited Mermaid syntax."""

    mermaid_code: str = Field(..., description="Kode diagram Mermaid yang akan divalidasi.")


class TranspileRequest(BaseModel):
    """End-to-end SOP-to-Flowchart transpilation request."""

    text: str = Field(..., description="Teks SOP berbahasa Indonesia.")
    title: str | None = Field(default=None, description="Judul opsional flowchart.")
    direction: FlowDirection = Field(default="TD", description="Arah flowchart (TD/LR/TB/RL).")
    model_backend: Literal["auto", "indobert", "svm"] | None = Field(default=None)
    use_llm: bool = Field(
        default=True,
        description="Jika True, sempurnakan IR menggunakan Ollama Llama 3.1.",
    )
    allow_fallback: bool = Field(
        default=True,
        description=(
            "Jika True dan Ollama gagal/offline, sistem beralih secara transparan ke "
            "Logical Parser deterministik (used_fallback=True)."
        ),
    )


class TranspileResponse(BaseModel):
    """Complete end-to-end response for POST /api/v1/transpile."""

    nlp_model: str
    nlp_model_type: str
    llm_model: str | None = None
    generation_mode: GenerationMode
    attempts: int = 0
    used_fallback: bool = False
    fallback_reason: str | None = None
    repair_history: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    timings_ms: dict[str, float] = Field(default_factory=dict)
    sentences: list[SentenceClassification]
    clauses: list[ParsedClause]
    flowchart_ir: FlowchartIR
    graph_validation: GraphValidationReport
    mermaid_code: str
    mermaid_validation: MermaidValidationReport


class SOPExamplePreset(BaseModel):
    """Curated Indonesian SOP example for quick demo & evaluation."""

    id: str
    title: str
    category: str
    description: str
    text: str
