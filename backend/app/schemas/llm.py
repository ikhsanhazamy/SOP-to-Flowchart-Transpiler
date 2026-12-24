"""API request and response schemas for LLM-assisted SOP structuring."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.flowchart_ir import (
    FlowDirection,
    FlowchartIR,
    GraphValidationReport,
)
from app.schemas.nlp import SentenceClassification


class StructureRequest(BaseModel):
    """Request payload for /api/v1/structure (NLP -> Logical Parser -> LLM)."""

    text: str = Field(..., description="Teks SOP berbahasa Indonesia.")
    title: str | None = Field(default=None, description="Judul opsional flowchart.")
    direction: FlowDirection = Field(default="TD", description="Arah diagram (TD/LR).")
    model_backend: Literal["auto", "indobert", "svm"] | None = Field(default=None)
    use_llm: bool = Field(
        default=True,
        description="Jika True, sempurnakan struktur menggunakan Ollama Llama 3.1.",
    )
    allow_fallback: bool = Field(
        default=False,
        description=(
            "Jika True dan Ollama gagal/tidak tersedia, kembalikan Draft IR valid dari "
            "Logical Parser secara transparan (used_fallback=True)."
        ),
    )


class StructureResponse(BaseModel):
    """Response payload for /api/v1/structure."""

    nlp_model: str
    nlp_model_type: str
    llm_model: str | None
    attempts: int
    used_fallback: bool
    fallback_reason: str | None = None
    repair_history: list[str] = Field(default_factory=list)
    sentences: list[SentenceClassification]
    flowchart_ir: FlowchartIR
    validation: GraphValidationReport
