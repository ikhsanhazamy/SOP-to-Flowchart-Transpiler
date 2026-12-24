"""Integration tests for FastAPI Health and NLP Classification endpoints."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import PROJECT_ROOT, Settings
from app.main import create_app
from app.nlp.svm import TFIDFSVMClassifier
from app.schemas.nlp import VALID_SOP_LABELS


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    tmp_dir: Path = tmp_path_factory.mktemp("api_nlp_models")
    svm_path = tmp_dir / "model.joblib"

    clf = TFIDFSVMClassifier(preserve_logic_words=True)
    clf.train_and_evaluate(PROJECT_ROOT / "research" / "datasets" / "dataset_sop.csv")
    clf.save(svm_path)

    settings = Settings(
        nlp_model_backend="auto",
        svm_model_path=str(svm_path),
        indobert_model_path=str(tmp_dir / "indobert_absent"),
    )
    app = create_app(settings=settings)
    with TestClient(app) as test_client:
        yield test_client


class TestHealthAndClassifyAPI:
    def test_health_endpoint(self, client: TestClient) -> None:
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["nlp_model_loaded"] is True
        assert data["nlp_model_type"] == "svm"
        assert data["svm_artifact_available"] is True

    def test_classify_valid_indonesian_sop(self, client: TestClient) -> None:
        sop_text = (
            "1. Nyalakan timbangan digital dan tunggu hingga layar menunjukkan angka nol.\n"
            "2. Jika layar timbangan menunjukkan angka minus, tekan tombol tare.\n"
            "3. Suhu penyimpanan bahan baku maksimal adalah 15 derajat celcius."
        )
        resp = client.post("/api/v1/classify", json={"text": sop_text})
        assert resp.status_code == 200
        body = resp.json()
        assert body["sentence_count"] == 3
        assert body["model_type"] == "svm"
        assert sum(body["label_summary"].values()) == 3

        labels = [s["label"] for s in body["sentences"]]
        for lbl in labels:
            assert lbl in VALID_SOP_LABELS
        assert labels[0] == "Tindakan"
        assert labels[1] == "Kondisi"

    def test_classify_empty_sop_returns_422(self, client: TestClient) -> None:
        resp = client.post("/api/v1/classify", json={"text": "   "})
        assert resp.status_code == 422
        body = resp.json()
        assert body["error_code"] == "EMPTY_SOP_INPUT"

    def test_classify_invalid_non_alpha_sop_returns_422(
        self, client: TestClient
    ) -> None:
        resp = client.post("/api/v1/classify", json={"text": "1234567890 !!!"})
        assert resp.status_code == 422
        body = resp.json()
        assert body["error_code"] == "INVALID_SOP_INPUT"

    def test_classify_missing_indobert_override_returns_503(
        self, client: TestClient
    ) -> None:
        resp = client.post(
            "/api/v1/classify",
            json={
                "text": "Siapkan alat dan bahan sebelum memulai proses.",
                "model_backend": "indobert",
            },
        )
        assert resp.status_code == 503
        body = resp.json()
        assert body["error_code"] == "MODEL_NOT_AVAILABLE"
