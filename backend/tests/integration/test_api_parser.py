"""Integration tests for POST /api/v1/parse endpoint."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import PROJECT_ROOT, Settings
from app.main import create_app


@pytest.fixture(scope="module")
def client() -> TestClient:
    svm_path: Path = PROJECT_ROOT / "models" / "svm_tfidf" / "model.joblib"
    settings = Settings(
        nlp_model_backend="svm",
        svm_model_path=str(svm_path),
    )
    app = create_app(settings=settings)
    with TestClient(app) as test_client:
        yield test_client


class TestParseEndpoint:
    def test_parse_sop_returns_valid_draft_ir(self, client: TestClient) -> None:
        sop_text = (
            "Nyalakan timbangan digital. Periksa apakah angka menunjukkan nol. "
            "Jika tidak, lakukan kalibrasi dan periksa kembali. "
            "Jika ya, letakkan wadah. Masukkan serbuk sesuai berat."
        )
        resp = client.post(
            "/api/v1/parse",
            json={"text": sop_text, "title": "SOP Timbangan", "direction": "LR"},
        )
        assert resp.status_code == 200
        body = resp.json()

        assert body["sentence_count"] == 5
        assert body["validation"]["valid"] is True
        assert body["draft_ir"]["metadata"]["title"] == "SOP Timbangan"
        assert body["draft_ir"]["metadata"]["direction"] == "LR"

        node_types = {n["type"] for n in body["draft_ir"]["nodes"]}
        assert {"start", "process", "decision", "end"}.issubset(node_types)

    def test_parse_empty_sop_returns_422(self, client: TestClient) -> None:
        resp = client.post("/api/v1/parse", json={"text": "   "})
        assert resp.status_code == 422
        assert resp.json()["error_code"] == "EMPTY_SOP_INPUT"
