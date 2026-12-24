"""Unit tests for SOPLogicalParser including 25-SOP Indonesian benchmark validation."""

from __future__ import annotations

import pandas as pd
import pytest

from app.core.config import PROJECT_ROOT, Settings
from app.nlp.registry import NLPModelRegistry
from app.parser.logical_parser import SOPLogicalParser
from app.schemas.nlp import SOPLabel, SentenceClassification
from app.services.nlp_service import NLPClassificationService


def _make_sent(sid: int, text: str, label: SOPLabel) -> SentenceClassification:
    probs = {"Tindakan": 0.05, "Kondisi": 0.05, "Informasi": 0.05}
    probs[label] = 0.9
    return SentenceClassification(
        sentence_id=sid,
        raw_text=text,
        preprocessed_text=text.lower(),
        label=label,
        confidence=0.9,
        probabilities=probs,
    )


@pytest.fixture(scope="module")
def parser() -> SOPLogicalParser:
    return SOPLogicalParser()


class TestSOPLogicalParser:
    def test_linear_sop_with_information_note(self, parser: SOPLogicalParser) -> None:
        sentences = [
            _make_sent(1, "Suhu penyimpanan bahan baku maksimal 15 derajat celcius.", "Informasi"),
            _make_sent(2, "Siapkan mortir dan stamper yang bersih.", "Tindakan"),
            _make_sent(3, "Timbang bahan aktif sesuai resep dokter.", "Tindakan"),
        ]
        result = parser.parse(sentences, title="SOP Penimbangan")
        assert result.validation.valid is True
        assert len(result.draft_ir.info_notes) == 1
        assert result.draft_ir.info_notes[0].sentence_id == 1

        node_types = [n.type for n in result.draft_ir.nodes]
        assert node_types == ["start", "process", "process", "end"]
        assert len(result.draft_ir.edges) == 3

    def test_paired_decision_merges_into_single_decision_node(
        self, parser: SOPLogicalParser
    ) -> None:
        sentences = [
            _make_sent(1, "Terima perangkat dari pengguna.", "Tindakan"),
            _make_sent(2, "Periksa kondisi perangkat.", "Tindakan"),
            _make_sent(3, "Jika perangkat rusak, catat kerusakan dan teruskan kepada teknisi.", "Kondisi"),
            _make_sent(4, "Jika perangkat tidak rusak, lakukan pengujian fungsi.", "Kondisi"),
        ]
        result = parser.parse(sentences)
        assert result.validation.valid is True

        decisions = [n for n in result.draft_ir.nodes if n.type == "decision"]
        assert len(decisions) == 1
        dec_id = decisions[0].id

        out_edges = [e for e in result.draft_ir.edges if e.source == dec_id]
        assert len(out_edges) == 2
        assert {e.condition for e in out_edges} == {"Ya", "Tidak"}

    def test_check_with_short_polarity_and_loop_back(
        self, parser: SOPLogicalParser
    ) -> None:
        sentences = [
            _make_sent(1, "Siapkan gelas ukur.", "Tindakan"),
            _make_sent(2, "Periksa volume air.", "Tindakan"),
            _make_sent(
                3,
                "Jika volume belum sesuai, tambahkan air sedikit demi sedikit lalu periksa kembali.",
                "Kondisi",
            ),
            _make_sent(4, "Jika volume sesuai, akhiri proses.", "Kondisi"),
        ]
        result = parser.parse(sentences)
        assert result.validation.valid is True

        decisions = [n for n in result.draft_ir.nodes if n.type == "decision"]
        assert len(decisions) == 1

        # Verify loop-back edge targets the check node ("Periksa volume air")
        check_node = next(
            n for n in result.draft_ir.nodes if "Periksa volume air" in n.label
        )
        loop_edges = [e for e in result.draft_ir.edges if e.target == check_node.id]
        # Incoming from step_1 + loop-back from "Tambahkan air..."
        assert len(loop_edges) >= 2

    def test_single_branch_condition_adds_complement_and_warning(
        self, parser: SOPLogicalParser
    ) -> None:
        sentences = [
            _make_sent(1, "Kumpulkan warga di balai dusun.", "Tindakan"),
            _make_sent(2, "Apabila cuaca hujan, pindahkan lokasi kegiatan ke dalam ruangan.", "Kondisi"),
            _make_sent(3, "Catat semua aspirasi masyarakat.", "Tindakan"),
        ]
        result = parser.parse(sentences)
        assert result.validation.valid is True
        assert any(
            w.code == "IMPLICIT_COMPLEMENT_BRANCH" for w in result.validation.warnings
        )

    def test_all_information_sentences_still_produce_valid_graph(
        self, parser: SOPLogicalParser
    ) -> None:
        sentences = [
            _make_sent(1, "Waktu operasional adalah pukul delapan hingga empat sore.", "Informasi"),
        ]
        result = parser.parse(sentences)
        assert result.validation.valid is True
        assert any(
            w.code == "NO_PROCEDURAL_STEPS_DETECTED" for w in result.validation.warnings
        )

    def test_benchmark_all_25_indonesian_sops_produce_valid_ir(
        self, parser: SOPLogicalParser
    ) -> None:
        """Verify NLP Engine + Logical Parser produce valid FlowchartIR on all 25 real SOPs."""
        benchmark_path = PROJECT_ROOT / "research" / "datasets" / "sop_dataset_mermaid.csv"
        svm_path = PROJECT_ROOT / "models" / "svm_tfidf" / "model.joblib"
        assert benchmark_path.exists()
        assert svm_path.exists()

        df = pd.read_csv(benchmark_path)
        assert len(df) == 25

        settings = Settings(nlp_model_backend="svm", svm_model_path=str(svm_path))
        nlp_service = NLPClassificationService(settings, NLPModelRegistry(settings))

        invalid_cases: list[tuple[int, list[str]]] = []
        for idx, row in df.iterrows():
            sop_text = str(row["input"])
            nlp_res = nlp_service.classify_sop(sop_text)
            parsed = parser.parse(nlp_res.sentences, nlp_model=nlp_res.model_name)
            if not parsed.validation.valid:
                invalid_cases.append(
                    (int(idx), [e.message for e in parsed.validation.errors])
                )

        assert invalid_cases == [], f"SOP benchmark gagal validasi IR: {invalid_cases}"
