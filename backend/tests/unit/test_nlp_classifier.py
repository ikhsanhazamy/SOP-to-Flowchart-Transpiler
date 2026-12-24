"""Unit tests for NLP classifiers (TF-IDF+SVM, IndoBERT loader, and Registry)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import PROJECT_ROOT, Settings
from app.core.exceptions import ModelNotAvailableError
from app.nlp.indobert import IndoBERTSOPClassifier, is_indobert_artifact_available
from app.nlp.registry import NLPModelRegistry
from app.nlp.svm import TFIDFSVMClassifier
from app.schemas.nlp import VALID_SOP_LABELS


DATASET_PATH = PROJECT_ROOT / "research" / "datasets" / "dataset_sop.csv"


class TestTFIDFSVMClassifier:
    def test_train_save_load_and_predict(self, tmp_path: Path) -> None:
        clf = TFIDFSVMClassifier(preserve_logic_words=True)
        metrics = clf.train_and_evaluate(DATASET_PATH)

        assert clf.is_ready
        assert metrics["dataset_size"] == 100
        assert 0.0 <= metrics["cross_validation"]["accuracy"] <= 1.0
        assert 0.0 <= metrics["cross_validation"]["macro_f1"] <= 1.0

        saved_path = tmp_path / "svm_test.joblib"
        clf.save(saved_path)
        assert saved_path.exists()

        reloaded = TFIDFSVMClassifier.load(saved_path)
        assert reloaded.is_ready

        samples = [
            "Siapkan mortir dan stamper yang bersih dan kering.",
            "Jika berat serbuk belum mencapai 50 gram, tambahkan bahan pengisi.",
            "Waktu operasional pelayanan adalah pukul delapan pagi hingga empat sore.",
        ]
        preds = reloaded.predict_batch(samples)
        assert len(preds) == 3

        for pred in preds:
            assert pred.label in VALID_SOP_LABELS
            assert 0.0 <= pred.confidence <= 1.0
            assert pytest.approx(sum(pred.probabilities.values()), abs=0.01) == 1.0

        # Conditional sentence should clearly be classified as Kondisi
        assert preds[1].label == "Kondisi"
        # Imperative action sentence should be classified as Tindakan
        assert preds[0].label == "Tindakan"

    def test_load_missing_artifact_raises_model_not_available(
        self, tmp_path: Path
    ) -> None:
        with pytest.raises(ModelNotAvailableError) as exc_info:
            TFIDFSVMClassifier.load(tmp_path / "missing.joblib")
        assert exc_info.value.error_code == "MODEL_NOT_AVAILABLE"
        assert exc_info.value.status_code == 503


class TestIndoBERTLoaderAndRegistry:
    def test_missing_indobert_artifact_detected(self, tmp_path: Path) -> None:
        empty_dir = tmp_path / "indobert_missing"
        assert not is_indobert_artifact_available(empty_dir)
        with pytest.raises(ModelNotAvailableError) as exc_info:
            IndoBERTSOPClassifier(empty_dir)
        assert exc_info.value.error_code == "MODEL_NOT_AVAILABLE"

    def test_registry_auto_falls_back_to_svm_when_indobert_missing(
        self, tmp_path: Path
    ) -> None:
        svm_path = tmp_path / "svm.joblib"
        clf = TFIDFSVMClassifier(preserve_logic_words=True)
        clf.train_and_evaluate(DATASET_PATH)
        clf.save(svm_path)

        settings = Settings(
            nlp_model_backend="auto",
            svm_model_path=str(svm_path),
            indobert_model_path=str(tmp_path / "no_indobert"),
        )
        registry = NLPModelRegistry(settings)
        selected = registry.get_classifier()
        assert selected.model_type == "svm"
        assert selected.is_ready

    def test_registry_strict_indobert_raises_when_missing(
        self, tmp_path: Path
    ) -> None:
        settings = Settings(
            nlp_model_backend="indobert",
            indobert_model_path=str(tmp_path / "no_indobert"),
        )
        registry = NLPModelRegistry(settings)
        with pytest.raises(ModelNotAvailableError):
            registry.get_classifier()
