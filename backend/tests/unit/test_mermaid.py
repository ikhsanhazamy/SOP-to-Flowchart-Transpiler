"""Unit tests for MermaidGenerator, label sanitization, and MermaidSyntaxValidator."""

from __future__ import annotations

import pytest

from app.core.exceptions import GraphValidationError, MermaidSyntaxError
from app.mermaid.generator import (
    MermaidGenerator,
    sanitize_mermaid_edge_label,
    sanitize_mermaid_label,
)
from app.mermaid.validator import MermaidSyntaxValidator
from app.schemas.flowchart_ir import FlowEdge, FlowNode, FlowchartIR, FlowchartMetadata


def _valid_branching_ir() -> FlowchartIR:
    return FlowchartIR(
        metadata=FlowchartMetadata(title="SOP Uji", direction="TD"),
        nodes=[
            FlowNode(id="START", type="start", label="Mulai"),
            FlowNode(id="N1", type="process", label='Periksa data [form] (wajib); "utama" <v1>'),
            FlowNode(id="N2", type="decision", label="Apakah data lengkap?"),
            FlowNode(id="N3", type="process", label="Catat permohonan\nke sistem"),
            FlowNode(id="N4", type="process", label="Minta pemohon melengkapi"),
            FlowNode(id="END", type="end", label="Selesai"),
        ],
        edges=[
            FlowEdge(source="START", target="N1"),
            FlowEdge(source="N1", target="N2"),
            FlowEdge(source="N2", target="N3", condition="Ya | Lengkap"),
            FlowEdge(source="N2", target="N4", condition="Tidak"),
            FlowEdge(source="N4", target="N1"),
            FlowEdge(source="N3", target="END"),
        ],
    )


def test_sanitize_mermaid_label_handles_special_chars_and_newlines() -> None:
    raw = 'Isi "formulir" <SOP>;\nbaris 2 #1 `kode`'
    sanitized = sanitize_mermaid_label(raw)
    assert '"' not in sanitized
    assert ";" not in sanitized
    assert "\n" not in sanitized
    assert "<" not in sanitized and ">" not in sanitized
    assert "`" not in sanitized
    assert "formulir" in sanitized


def test_sanitize_mermaid_label_truncates_and_handles_empty() -> None:
    assert sanitize_mermaid_label("   \n\t  ") == "Langkah"
    long_label = "A" * 150
    out = sanitize_mermaid_label(long_label, max_length=60)
    assert len(out) <= 60
    assert out.endswith("...")


def test_sanitize_mermaid_edge_label_strips_pipes_and_arrows() -> None:
    assert sanitize_mermaid_edge_label("Ya | Benar --> OK") == "Ya Benar - OK"
    assert sanitize_mermaid_edge_label("   ") == "Ya"


def test_mermaid_generator_produces_valid_code_for_branching_and_loop() -> None:
    gen = MermaidGenerator()
    code, report = gen.generate(_valid_branching_ir())

    assert report.valid is True
    assert report.direction == "TD"
    assert report.node_count == 6
    assert report.edge_count == 6
    assert code.startswith("flowchart TD\n")
    assert 'START(["Mulai"])' in code
    assert 'N2{"Apakah data lengkap?"}' in code
    assert "N2 -->|Ya Lengkap| N3" in code
    assert "N4 --> N1" in code


def test_mermaid_generator_supports_direction_override() -> None:
    gen = MermaidGenerator()
    code, report = gen.generate(_valid_branching_ir(), direction="LR")
    assert report.valid is True
    assert report.direction == "LR"
    assert code.startswith("flowchart LR\n")


def test_mermaid_generator_rejects_invalid_graph_invariants() -> None:
    gen = MermaidGenerator()
    broken_ir = FlowchartIR(
        nodes=[
            FlowNode(id="START", type="start", label="Mulai"),
            FlowNode(id="D1", type="decision", label="Valid?"),
            FlowNode(id="END", type="end", label="Selesai"),
        ],
        edges=[
            FlowEdge(source="START", target="D1"),
            FlowEdge(source="D1", target="END", condition="Ya"),
        ],
    )
    with pytest.raises(GraphValidationError) as exc_info:
        gen.generate(broken_ir)
    assert exc_info.value.error_code == "INCOMPLETE_DECISION_BRANCH"


@pytest.mark.parametrize(
    ("code", "expected_error_code"),
    [
        ("", "EMPTY_MERMAID_CODE"),
        ("%% hanya komentar\n   ", "EMPTY_MERMAID_CODE"),
        ("sequenceDiagram\nA->>B: Halo", "INVALID_MERMAID_HEADER"),
        ('flowchart TD\nA(["Mulai)\nA --> B', "UNBALANCED_QUOTES"),
        ("flowchart TD\nA[Mulai\nA --> B", "UNBALANCED_DELIMITERS"),
        ("flowchart TD\nA --> |Ya B", "UNCLOSED_EDGE_LABEL"),
        ("flowchart TD\nA -->|| B", "EMPTY_EDGE_LABEL"),
        ("flowchart TD\nA[Mulai]; B[Selesai]", "UNESCAPED_SEMICOLON"),
        ("flowchart TD\nA[Mulai]\nB[Selesai]", "MISSING_EDGES"),
    ],
)
def test_mermaid_syntax_validator_catches_invalid_syntax(
    code: str, expected_error_code: str
) -> None:
    validator = MermaidSyntaxValidator()
    report = validator.validate(code)
    assert report.valid is False
    codes = {issue.code for issue in report.errors}
    assert expected_error_code in codes

    with pytest.raises(MermaidSyntaxError):
        validator.assert_valid(code)


def test_mermaid_syntax_validator_accepts_compact_inline_edges() -> None:
    validator = MermaidSyntaxValidator()
    code = (
        "flowchart TD\n"
        "A([Mulai]) --> B[Periksa dokumen]\n"
        "B --> C{Lengkap?}\n"
        "C -->|Ya| D([Selesai])\n"
        "C -->|Tidak| E[Lengkapi dokumen]\n"
        "E --> B"
    )
    report = validator.validate(code)
    assert report.valid is True
    assert report.node_count == 5
    assert report.edge_count == 5


def test_mermaid_generator_remaps_reserved_lowercase_end_node_id() -> None:
    ir = FlowchartIR(
        nodes=[
            FlowNode(id="start", type="start", label="Mulai"),
            FlowNode(id="n1", type="process", label="Catat tanda terima"),
            FlowNode(id="end", type="end", label="Selesai"),
        ],
        edges=[
            FlowEdge(source="start", target="n1"),
            FlowEdge(source="n1", target="end"),
        ],
    )
    gen = MermaidGenerator()
    code, report = gen.generate(ir)
    assert report.valid is True
    assert 'end(["Selesai"])' not in code
    assert 'END_NODE(["Selesai"])' in code
    assert "n1 --> END_NODE" in code


def test_mermaid_validator_rejects_reserved_lowercase_end_node_id() -> None:
    validator = MermaidSyntaxValidator()
    bad_code = (
        "flowchart TD\n"
        '    start(["Mulai"])\n'
        '    end(["Selesai"])\n'
        "    start --> end"
    )
    report = validator.validate(bad_code)
    assert report.valid is False

