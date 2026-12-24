"""Unit tests for FlowchartIRValidator reliability invariants."""

from __future__ import annotations

import pytest

from app.core.exceptions import GraphValidationError
from app.parser.graph_validator import FlowchartIRValidator
from app.schemas.flowchart_ir import FlowEdge, FlowNode, FlowchartIR


@pytest.fixture(scope="module")
def validator() -> FlowchartIRValidator:
    return FlowchartIRValidator()


class TestFlowchartIRValidator:
    def test_valid_branching_and_looping_flowchart(
        self, validator: FlowchartIRValidator
    ) -> None:
        ir = FlowchartIR(
            nodes=[
                FlowNode(id="start", type="start", label="Mulai"),
                FlowNode(id="step_1", type="process", label="Periksa suhu ruangan"),
                FlowNode(id="dec_1", type="decision", label="Suhu dalam rentang?"),
                FlowNode(id="step_2", type="process", label="Aktifkan pengatur suhu"),
                FlowNode(id="step_3", type="process", label="Catat suhu"),
                FlowNode(id="end", type="end", label="Selesai"),
            ],
            edges=[
                FlowEdge(source="start", target="step_1"),
                FlowEdge(source="step_1", target="dec_1"),
                FlowEdge(source="dec_1", target="step_2", condition="Tidak"),
                FlowEdge(source="step_2", target="step_1"),
                FlowEdge(source="dec_1", target="step_3", condition="Ya"),
                FlowEdge(source="step_3", target="end"),
            ],
        )
        report = validator.assert_valid(ir)
        assert report.valid is True
        assert report.errors == []

    def test_condition_without_two_branches_fails(
        self, validator: FlowchartIRValidator
    ) -> None:
        ir = FlowchartIR(
            nodes=[
                FlowNode(id="start", type="start", label="Mulai"),
                FlowNode(id="dec_1", type="decision", label="Dokumen lengkap?"),
                FlowNode(id="step_1", type="process", label="Proses permohonan"),
                FlowNode(id="end", type="end", label="Selesai"),
            ],
            edges=[
                FlowEdge(source="start", target="dec_1"),
                FlowEdge(source="dec_1", target="step_1", condition="Ya"),
                FlowEdge(source="step_1", target="end"),
            ],
        )
        with pytest.raises(GraphValidationError) as exc_info:
            validator.assert_valid(ir)
        assert exc_info.value.error_code == "INCOMPLETE_DECISION_BRANCH"

    def test_process_without_terminal_path_fails(
        self, validator: FlowchartIRValidator
    ) -> None:
        ir = FlowchartIR(
            nodes=[
                FlowNode(id="start", type="start", label="Mulai"),
                FlowNode(id="dec_1", type="decision", label="Data valid?"),
                FlowNode(id="step_ok", type="process", label="Simpan data"),
                FlowNode(id="step_dead", type="process", label="Catat log tanpa akhir"),
                FlowNode(id="end", type="end", label="Selesai"),
            ],
            edges=[
                FlowEdge(source="start", target="dec_1"),
                FlowEdge(source="dec_1", target="step_ok", condition="Ya"),
                FlowEdge(source="dec_1", target="step_dead", condition="Tidak"),
                FlowEdge(source="step_ok", target="end"),
            ],
        )
        with pytest.raises(GraphValidationError) as exc_info:
            validator.assert_valid(ir)
        assert exc_info.value.error_code == "DANGLING_PROCESS_NODE"

    def test_inescapable_cycle_without_path_to_end_fails(
        self, validator: FlowchartIRValidator
    ) -> None:
        ir = FlowchartIR(
            nodes=[
                FlowNode(id="start", type="start", label="Mulai"),
                FlowNode(id="step_1", type="process", label="Langkah A"),
                FlowNode(id="step_2", type="process", label="Langkah B"),
                FlowNode(id="end", type="end", label="Selesai"),
            ],
            edges=[
                FlowEdge(source="start", target="step_1"),
                FlowEdge(source="step_1", target="step_2"),
                FlowEdge(source="step_2", target="step_1"),
            ],
        )
        report = validator.validate(ir)
        assert report.valid is False
        codes = {e.code for e in report.errors}
        assert "DANGLING_PROCESS_NODE" in codes
        assert "END_HAS_NO_INCOMING_EDGE" in codes

    def test_missing_start_and_missing_end_detected(
        self, validator: FlowchartIRValidator
    ) -> None:
        ir = FlowchartIR(
            nodes=[
                FlowNode(id="step_1", type="process", label="Langkah 1"),
                FlowNode(id="step_2", type="process", label="Langkah 2"),
            ],
            edges=[FlowEdge(source="step_1", target="step_2")],
        )
        report = validator.validate(ir)
        assert report.valid is False
        codes = {e.code for e in report.errors}
        assert "MISSING_START_NODE" in codes
        assert "MISSING_END_NODE" in codes

    def test_unreachable_orphan_node_detected(
        self, validator: FlowchartIRValidator
    ) -> None:
        ir = FlowchartIR(
            nodes=[
                FlowNode(id="start", type="start", label="Mulai"),
                FlowNode(id="step_1", type="process", label="Langkah utama"),
                FlowNode(id="orphan", type="process", label="Langkah terisolasi"),
                FlowNode(id="end", type="end", label="Selesai"),
            ],
            edges=[
                FlowEdge(source="start", target="step_1"),
                FlowEdge(source="step_1", target="end"),
                FlowEdge(source="orphan", target="end"),
            ],
        )
        report = validator.validate(ir)
        assert report.valid is False
        codes = {e.code for e in report.errors}
        assert "UNREACHABLE_NODE" in codes

    def test_duplicate_or_missing_decision_branch_labels_detected(
        self, validator: FlowchartIRValidator
    ) -> None:
        ir = FlowchartIR(
            nodes=[
                FlowNode(id="start", type="start", label="Mulai"),
                FlowNode(id="dec_1", type="decision", label="Lanjut?"),
                FlowNode(id="step_1", type="process", label="Aksi 1"),
                FlowNode(id="step_2", type="process", label="Aksi 2"),
                FlowNode(id="end", type="end", label="Selesai"),
            ],
            edges=[
                FlowEdge(source="start", target="dec_1"),
                FlowEdge(source="dec_1", target="step_1", condition="Ya"),
                FlowEdge(source="dec_1", target="step_2", condition="Ya"),
                FlowEdge(source="step_1", target="end"),
                FlowEdge(source="step_2", target="end"),
            ],
        )
        report = validator.validate(ir)
        assert report.valid is False
        assert any(e.code == "DUPLICATE_BRANCH_LABEL" for e in report.errors)
