"""Structured exception hierarchy for the SOP-to-Flowchart Transpiler."""

from __future__ import annotations

from typing import Any


class TranspilerError(Exception):
    """Base exception with HTTP status code and machine-readable error code."""

    def __init__(
        self,
        message: str,
        *,
        error_code: str = "TRANSPILER_ERROR",
        status_code: int = 500,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "error_code": self.error_code,
            "message": self.message,
            "details": self.details,
        }


class EmptySOPInputError(TranspilerError):
    """Raised when the provided SOP text is empty or whitespace-only."""

    def __init__(self, message: str = "Teks SOP tidak boleh kosong.") -> None:
        super().__init__(
            message,
            error_code="EMPTY_SOP_INPUT",
            status_code=422,
        )


class InvalidSOPInputError(TranspilerError):
    """Raised when the SOP text is malformed, too short, too long, or non-textual."""

    def __init__(
        self,
        message: str = "Input SOP tidak valid.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            error_code="INVALID_SOP_INPUT",
            status_code=422,
            details=details,
        )


class ModelNotAvailableError(TranspilerError):
    """Raised when a required NLP or LLM model artifact is missing or incompatible."""

    def __init__(
        self,
        message: str,
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            error_code="MODEL_NOT_AVAILABLE",
            status_code=503,
            details=details,
        )


class OllamaUnavailableError(TranspilerError):
    """Raised when the local Ollama service cannot be reached."""

    def __init__(
        self,
        message: str = "Koneksi ke layanan Ollama terputus atau tidak tersedia.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            error_code="OLLAMA_UNAVAILABLE",
            status_code=503,
            details=details,
        )


class InvalidLLMOutputError(TranspilerError):
    """Raised when LLM output fails JSON parsing or schema validation."""

    def __init__(
        self,
        message: str = "Output JSON dari LLM tidak valid.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            error_code="INVALID_LLM_JSON",
            status_code=502,
            details=details,
        )


class GraphValidationError(TranspilerError):
    """Raised when FlowchartIR violates structural reliability invariants."""

    def __init__(
        self,
        message: str,
        *,
        error_code: str = "GRAPH_VALIDATION_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            error_code=error_code,
            status_code=422,
            details=details,
        )


class MermaidSyntaxError(TranspilerError):
    """Raised when generated Mermaid diagram code fails syntax validation."""

    def __init__(
        self,
        message: str = "Terjadi kesalahan sintaks pada diagram Mermaid.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            error_code="MERMAID_SYNTAX_ERROR",
            status_code=500,
            details=details,
        )
