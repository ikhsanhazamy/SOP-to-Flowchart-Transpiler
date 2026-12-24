"""Structured JSON LLM orchestrator with Pydantic + Graph validation and retry/repair loop."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from app.core.exceptions import (
    InvalidLLMOutputError,
    ModelNotAvailableError,
    OllamaUnavailableError,
)
from app.llm.ollama_client import OllamaClient
from app.llm.prompts import SYSTEM_PROMPT, build_repair_prompt, build_structuring_prompt
from app.parser.graph_validator import FlowchartIRValidator
from app.schemas.flowchart_ir import (
    FlowDirection,
    FlowchartIR,
    FlowchartMetadata,
    GraphValidationReport,
    InfoNote,
    LogicalParseResult,
)
from app.schemas.nlp import SentenceClassification

logger = logging.getLogger(__name__)

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", flags=re.IGNORECASE)


@dataclass
class LLMStructuringResult:
    """Result of LLM structuring stage with full attempt & fallback transparency."""

    ir: FlowchartIR
    validation: GraphValidationReport
    attempts: int
    used_fallback: bool = False
    fallback_reason: str | None = None
    repair_history: list[str] = field(default_factory=list)
    llm_model: str | None = None


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse raw LLM output into a JSON dictionary, stripping markdown fences if present."""
    cleaned = _CODE_FENCE_RE.sub("", raw_text.strip()).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fallback slice between outermost '{' and '}'
    start_idx = cleaned.find("{")
    end_idx = cleaned.rfind("}")
    if start_idx != -1 and end_idx > start_idx:
        candidate = cleaned[start_idx : end_idx + 1]
        parsed = json.loads(candidate)
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("Respons LLM tidak memuat objek JSON yang valid.")


class LLMSOPStructurer:
    """Refines Logical Parser draft IR using Ollama Llama 3.1 with strict validation & retries."""

    def __init__(
        self,
        ollama_client: OllamaClient,
        *,
        validator: FlowchartIRValidator | None = None,
        max_retries: int = 3,
    ) -> None:
        self.ollama_client = ollama_client
        self.validator = validator or FlowchartIRValidator()
        self.max_retries = max(1, max_retries)

    def structure(
        self,
        *,
        raw_sop_text: str,
        nlp_sentences: list[SentenceClassification],
        parse_result: LogicalParseResult,
        title: str = "Flowchart SOP",
        direction: FlowDirection = "TD",
        nlp_model: str | None = None,
        allow_fallback: bool = False,
    ) -> LLMStructuringResult:
        """Call Ollama Llama 3.1 to generate a validated FlowchartIR with automatic self-repair.

        Args:
            raw_sop_text: Original SOP text.
            nlp_sentences: 3-class NLP classification outputs.
            parse_result: Logical Parser draft output.
            title: Flowchart title.
            direction: Diagram direction ('TD', 'LR', etc.).
            nlp_model: Active NLP model identifier.
            allow_fallback: If True and Ollama is unavailable or fails all retries, return the
                validated Logical Parser draft IR with transparent fallback metadata.
        """
        user_prompt = build_structuring_prompt(
            raw_sop_text=raw_sop_text,
            nlp_sentences=nlp_sentences,
            draft_ir=parse_result.draft_ir,
            title=title,
            direction=direction,
        )

        messages: list[dict[str, str]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]

        repair_history: list[str] = []

        for attempt in range(1, self.max_retries + 1):
            try:
                raw_reply = self.ollama_client.chat_json(
                    messages,
                    temperature=0.1 if attempt == 1 else 0.0,
                )
            except (OllamaUnavailableError, ModelNotAvailableError) as exc:
                if allow_fallback and parse_result.validation.valid:
                    logger.warning(
                        "Ollama gagal (%s). Menggunakan fallback Draft IR dari Logical Parser.",
                        exc.error_code,
                    )
                    return LLMStructuringResult(
                        ir=parse_result.draft_ir,
                        validation=parse_result.validation,
                        attempts=attempt,
                        used_fallback=True,
                        fallback_reason=f"{exc.error_code}: {exc.message}",
                        repair_history=repair_history,
                        llm_model=None,
                    )
                raise

            # Step 1: Parse JSON & validate Pydantic schema
            try:
                payload = extract_json_object(raw_reply)
                candidate_ir = self._normalize_and_parse_ir(
                    payload,
                    title=title,
                    direction=direction,
                    nlp_model=nlp_model,
                    default_info_notes=parse_result.draft_ir.info_notes,
                )
            except (ValueError, json.JSONDecodeError, ValidationError) as exc:
                err_msg = f"Attempt {attempt} JSON/Schema error: {exc}"
                logger.warning(err_msg)
                repair_history.append(err_msg)
                messages.append({"role": "assistant", "content": raw_reply})
                messages.append({"role": "user", "content": build_repair_prompt(str(exc))})
                continue

            # Step 2: Validate structural reliability invariants on FlowchartIR
            report = self.validator.validate(candidate_ir)
            if report.valid:
                return LLMStructuringResult(
                    ir=candidate_ir,
                    validation=report,
                    attempts=attempt,
                    used_fallback=False,
                    repair_history=repair_history,
                    llm_model=self.ollama_client.model,
                )

            graph_err_lines = "\n".join(
                f"- [{issue.code}] {issue.message}" for issue in report.errors
            )
            err_msg = f"Attempt {attempt} Graph invariant error:\n{graph_err_lines}"
            logger.warning(err_msg)
            repair_history.append(err_msg)
            messages.append({"role": "assistant", "content": raw_reply})
            messages.append({"role": "user", "content": build_repair_prompt(graph_err_lines)})

        # All retry attempts exhausted
        if allow_fallback and parse_result.validation.valid:
            return LLMStructuringResult(
                ir=parse_result.draft_ir,
                validation=parse_result.validation,
                attempts=self.max_retries,
                used_fallback=True,
                fallback_reason=(
                    f"INVALID_LLM_JSON: Output LLM gagal validasi setelah {self.max_retries} percobaan."
                ),
                repair_history=repair_history,
                llm_model=None,
            )

        raise InvalidLLMOutputError(
            f"Output LLM gagal memenuhi skema JSON/invarian flowchart setelah {self.max_retries} percobaan.",
            details={
                "attempts": self.max_retries,
                "model": self.ollama_client.model,
                "repair_history": repair_history,
            },
        )

    def _normalize_and_parse_ir(
        self,
        payload: dict[str, Any],
        *,
        title: str,
        direction: FlowDirection,
        nlp_model: str | None,
        default_info_notes: list[InfoNote],
    ) -> FlowchartIR:
        """Normalize metadata & info_notes and strictly validate via Pydantic FlowchartIR."""
        raw_meta = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
        resolved_title = str(raw_meta.get("title") or title or "Flowchart SOP").strip()
        resolved_direction = raw_meta.get("direction", direction)
        if resolved_direction not in ("TD", "LR", "TB", "RL"):
            resolved_direction = direction

        normalized = {
            "metadata": FlowchartMetadata(
                title=resolved_title or "Flowchart SOP",
                direction=resolved_direction,
                nlp_model=nlp_model,
                llm_model=self.ollama_client.model,
                generation_mode="hybrid_llm",
            ).model_dump(),
            "nodes": payload.get("nodes", []),
            "edges": payload.get("edges", []),
            "info_notes": (
                payload.get("info_notes")
                if isinstance(payload.get("info_notes"), list)
                else [n.model_dump() for n in default_info_notes]
            ),
        }
        return FlowchartIR.model_validate(normalized)
