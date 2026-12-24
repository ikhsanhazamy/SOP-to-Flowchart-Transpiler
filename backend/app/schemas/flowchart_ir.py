"""Intermediate Representation (JSON) and Logical Parser schemas."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.nlp import SOPLabel

NodeType = Literal["start", "process", "decision", "end"]
FlowDirection = Literal["TD", "LR", "TB", "RL"]
LogicalStepType = Literal[
    "action",
    "check",
    "conditional_branch",
    "information",
]

NODE_ID_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


class FlowNode(BaseModel):
    """Single node in the Flowchart Intermediate Representation."""

    id: str = Field(..., description="ID unik node (alfanumerik & underscore).")
    type: NodeType = Field(..., description="Tipe node: start, process, decision, end.")
    label: str = Field(..., min_length=1, description="Teks label yang ditampilkan pada node.")
    source_sentence_ids: list[int] = Field(
        default_factory=list,
        description="Daftar ID kalimat SOP asal yang memetakan ke node ini.",
    )
    nlp_label: SOPLabel | None = Field(
        default=None,
        description="Label hasil klasifikasi NLP kalimat asal (jika ada).",
    )

    @field_validator("id")
    @classmethod
    def validate_node_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not NODE_ID_PATTERN.match(cleaned):
            raise ValueError(
                f"ID node '{value}' tidak valid. Harus diawali huruf dan hanya berisi "
                "huruf, angka, atau underscore (^[A-Za-z][A-Za-z0-9_]*$)."
            )
        return cleaned

    @field_validator("label")
    @classmethod
    def validate_label(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Label node tidak boleh kosong.")
        return cleaned


class FlowEdge(BaseModel):
    """Directed edge connecting two nodes in the FlowchartIR."""

    source: str = Field(..., description="ID node asal.")
    target: str = Field(..., description="ID node tujuan.")
    condition: str | None = Field(
        default=None,
        description="Label cabang kondisi (wajib diisi jika source bertipe decision).",
    )

    @field_validator("source", "target")
    @classmethod
    def validate_endpoint_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not NODE_ID_PATTERN.match(cleaned):
            raise ValueError(f"ID endpoint edge '{value}' tidak valid.")
        return cleaned

    @field_validator("condition")
    @classmethod
    def normalize_condition(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None


class InfoNote(BaseModel):
    """Non-procedural informational sentence preserved as structured SOP metadata."""

    sentence_id: int = Field(..., ge=1)
    text: str = Field(..., min_length=1)
    nlp_label: Literal["Informasi"] = "Informasi"


class FlowchartMetadata(BaseModel):
    """Metadata describing how the FlowchartIR was generated."""

    title: str = Field(default="Flowchart SOP", min_length=1)
    direction: FlowDirection = Field(default="TD")
    nlp_model: str | None = Field(default=None)
    llm_model: str | None = Field(default=None)
    generation_mode: Literal["logical_parser", "hybrid_llm"] = Field(
        default="logical_parser"
    )


class FlowchartIR(BaseModel):
    """Canonical JSON Intermediate Representation linking SOP logic to Mermaid."""

    metadata: FlowchartMetadata = Field(default_factory=FlowchartMetadata)
    nodes: list[FlowNode] = Field(..., min_length=2)
    edges: list[FlowEdge] = Field(..., min_length=1)
    info_notes: list[InfoNote] = Field(default_factory=list)


class ValidationIssue(BaseModel):
    """Single structural validation error or warning on a FlowchartIR."""

    code: str
    severity: Literal["error", "warning"] = "error"
    message: str
    node_id: str | None = None


class GraphValidationReport(BaseModel):
    """Structured result of FlowchartIR reliability invariant checks."""

    valid: bool
    errors: list[ValidationIssue] = Field(default_factory=list)
    warnings: list[ValidationIssue] = Field(default_factory=list)


class ParsedClause(BaseModel):
    """Intermediate linguistic parse of a classified Indonesian SOP sentence."""

    sentence_id: int = Field(..., ge=1)
    raw_text: str
    nlp_label: SOPLabel
    step_type: LogicalStepType
    condition_text: str | None = None
    branch_label: str | None = None
    action_text: str | None = None
    is_negated_condition: bool = False
    is_short_polarity: bool = False
    loops_back: bool = False
    terminates_process: bool = False


class LogicalParseResult(BaseModel):
    """Full output of the Logical Parser stage (clauses + draft IR + validation)."""

    clauses: list[ParsedClause]
    draft_ir: FlowchartIR
    validation: GraphValidationReport


class ParseRequest(BaseModel):
    """API request payload for running NLP + Logical Parser."""

    text: str = Field(..., description="Teks SOP berbahasa Indonesia.")
    title: str | None = Field(default=None, description="Judul opsional flowchart.")
    direction: FlowDirection = Field(default="TD", description="Arah diagram (TD/LR).")
    model_backend: Literal["auto", "indobert", "svm"] | None = Field(default=None)


class ParseResponse(BaseModel):
    """API response payload for /api/v1/parse."""

    nlp_model: str
    nlp_model_type: str
    sentence_count: int
    clauses: list[ParsedClause]
    draft_ir: FlowchartIR
    validation: GraphValidationReport
