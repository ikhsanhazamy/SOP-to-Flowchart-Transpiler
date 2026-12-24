"""Integration tests for GET /api/v1/health (Ollama status) and POST /api/v1/structure."""

from __future__ import annotations

import json

import httpx
from fastapi.testclient import TestClient

from app.core.config import PROJECT_ROOT, Settings
from app.llm.ollama_client import OllamaClient
from app.main import create_app


VALID_LLM_RESPONSE = json.dumps(
    {
        "metadata": {"title": "SOP Pengujian Perangkat", "direction": "TD"},
        "nodes": [
            {"id": "start", "type": "start", "label": "Mulai", "source_sentence_ids": [], "nlp_label": None},
            {"id": "step_1", "type": "process", "label": "Periksa kondisi perangkat", "source_sentence_ids": [1], "nlp_label": "Tindakan"},
            {"id": "dec_1", "type": "decision", "label": "Perangkat normal?", "source_sentence_ids": [2, 3], "nlp_label": "Kondisi"},
            {"id": "step_2", "type": "process", "label": "Catat status perangkat", "source_sentence_ids": [2], "nlp_label": "Kondisi"},
            {"id": "step_3", "type": "process", "label": "Kirim perangkat ke teknisi", "source_sentence_ids": [3], "nlp_label": "Kondisi"},
            {"id": "end", "type": "end", "label": "Selesai", "source_sentence_ids": [], "nlp_label": None},
        ],
        "edges": [
            {"source": "start", "target": "step_1", "condition": None},
            {"source": "step_1", "target": "dec_1", "condition": None},
            {"source": "dec_1", "target": "step_2", "condition": "Ya"},
            {"source": "dec_1", "target": "step_3", "condition": "Tidak"},
            {"source": "step_2", "target": "end", "condition": None},
            {"source": "step_3", "target": "end", "condition": None},
        ],
        "info_notes": [],
    }
)


def _make_client(transport: httpx.BaseTransport) -> TestClient:
    svm_path = PROJECT_ROOT / "models" / "svm_tfidf" / "model.joblib"
    settings = Settings(
        nlp_model_backend="svm",
        svm_model_path=str(svm_path),
        ollama_model="llama3.1",
        ollama_max_retries=2,
    )
    ollama = OllamaClient(model="llama3.1", transport=transport)
    app = create_app(settings=settings, ollama_client=ollama)
    return TestClient(app)


class TestStructureAndOllamaHealthAPI:
    def test_health_reports_live_ollama_status(self) -> None:
        def handler(_req: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"models": [{"name": "llama3.1:latest"}]})

        with _make_client(httpx.MockTransport(handler)) as client:
            resp = client.get("/api/v1/health")
            assert resp.status_code == 200
            data = resp.json()
            assert data["ollama_reachable"] is True
            assert data["ollama_model_available"] is True

    def test_structure_endpoint_hybrid_llm_success(self) -> None:
        def handler(_req: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"message": {"content": VALID_LLM_RESPONSE}})

        with _make_client(httpx.MockTransport(handler)) as client:
            resp = client.post(
                "/api/v1/structure",
                json={
                    "text": (
                        "Periksa kondisi perangkat. "
                        "Jika perangkat normal, catat status perangkat. "
                        "Jika perangkat tidak normal, kirim ke teknisi."
                    ),
                    "title": "SOP Pengujian Perangkat",
                },
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["llm_model"] == "llama3.1"
            assert body["attempts"] == 1
            assert body["used_fallback"] is False
            assert body["validation"]["valid"] is True
            assert body["flowchart_ir"]["metadata"]["generation_mode"] == "hybrid_llm"

    def test_structure_endpoint_ollama_down_returns_503(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("Connection refused", request=req)

        with _make_client(httpx.MockTransport(handler)) as client:
            resp = client.post(
                "/api/v1/structure",
                json={"text": "Nyalakan mesin dan periksa indikator."},
            )
            assert resp.status_code == 503
            assert resp.json()["error_code"] == "OLLAMA_UNAVAILABLE"

    def test_structure_endpoint_allow_fallback_returns_200_with_flag(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("Connection refused", request=req)

        with _make_client(httpx.MockTransport(handler)) as client:
            resp = client.post(
                "/api/v1/structure",
                json={
                    "text": "Nyalakan mesin. Periksa indikator. Jika normal, jalankan produksi.",
                    "allow_fallback": True,
                },
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["used_fallback"] is True
            assert body["validation"]["valid"] is True
            assert body["flowchart_ir"]["metadata"]["generation_mode"] == "logical_parser"

    def test_structure_endpoint_use_llm_false_skips_ollama(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            raise AssertionError("Ollama tidak boleh dipanggil saat use_llm=False")

        with _make_client(httpx.MockTransport(handler)) as client:
            resp = client.post(
                "/api/v1/structure",
                json={
                    "text": "Siapkan alat ukur. Lakukan pengukuran. Catat hasil.",
                    "use_llm": False,
                },
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["attempts"] == 0
            assert body["llm_model"] is None
            assert body["validation"]["valid"] is True
