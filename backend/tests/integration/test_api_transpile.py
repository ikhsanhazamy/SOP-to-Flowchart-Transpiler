"""Integration tests for Phase 5-7 endpoints and all 8 mandatory error scenarios."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.core.exceptions import ModelNotAvailableError, OllamaUnavailableError
from app.llm.ollama_client import OllamaHealthStatus
from app.main import create_app


class _FakeOllamaClient:
    """Deterministic fake Ollama client for end-to-end API testing."""

    def __init__(self, *, mode: str = "valid", model: str = "llama3.1") -> None:
        self.base_url = "http://127.0.0.1:11434"
        self.model = model
        self.mode = mode
        self.calls = 0

    def check_health(self) -> OllamaHealthStatus:
        if self.mode == "offline":
            return OllamaHealthStatus(
                configured_url=self.base_url,
                configured_model=self.model,
                reachable=False,
                model_available=False,
                error="Connection refused",
            )
        if self.mode == "missing_model":
            return OllamaHealthStatus(
                configured_url=self.base_url,
                configured_model=self.model,
                reachable=True,
                model_available=False,
                error="Model tidak tersedia",
            )
        return OllamaHealthStatus(
            configured_url=self.base_url,
            configured_model=self.model,
            reachable=True,
            model_available=True,
        )

    def chat_json(self, _messages: list[dict[str, str]], *, temperature: float = 0.1) -> str:
        self.calls += 1
        if self.mode == "offline":
            raise OllamaUnavailableError("Ollama tidak berjalan.")
        if self.mode == "missing_model":
            raise ModelNotAvailableError("Model llama3.1 belum diunduh.")
        if self.mode == "bad_json":
            return "Bukan JSON yang valid sama sekali!"

        return json.dumps(
            {
                "metadata": {"title": "SOP Uji Hybrid", "direction": "TD"},
                "nodes": [
                    {"id": "START", "type": "start", "label": "Mulai"},
                    {"id": "N1", "type": "process", "label": "Periksa dokumen"},
                    {"id": "N2", "type": "decision", "label": "Dokumen lengkap?"},
                    {"id": "N3", "type": "process", "label": "Proses permohonan"},
                    {"id": "N4", "type": "process", "label": "Kembalikan ke pemohon"},
                    {"id": "END", "type": "end", "label": "Selesai"},
                ],
                "edges": [
                    {"source": "START", "target": "N1", "condition": None},
                    {"source": "N1", "target": "N2", "condition": None},
                    {"source": "N2", "target": "N3", "condition": "Ya"},
                    {"source": "N2", "target": "N4", "condition": "Tidak"},
                    {"source": "N3", "target": "END", "condition": None},
                    {"source": "N4", "target": "END", "condition": None},
                ],
                "info_notes": [],
            }
        )


SAMPLE_SOP = (
    "Petugas menerima dokumen. Periksa kelengkapan dokumen. "
    "Jika dokumen lengkap, proses permohonan. "
    "Jika dokumen tidak lengkap, kembalikan kepada pemohon."
)


def test_transpile_logical_parser_mode_end_to_end() -> None:
    app = create_app(ollama_client=_FakeOllamaClient(mode="offline"))
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/transpile",
            json={
                "text": SAMPLE_SOP,
                "title": "SOP Dokumen",
                "direction": "LR",
                "use_llm": False,
            },
        )
    assert res.status_code == 200
    body = res.json()
    assert body["generation_mode"] == "logical_parser"
    assert body["used_fallback"] is False
    assert body["graph_validation"]["valid"] is True
    assert body["mermaid_validation"]["valid"] is True
    assert body["mermaid_code"].startswith("flowchart LR\n")
    assert body["timings_ms"]["total_ms"] >= 0
    assert len(body["sentences"]) >= 3


def test_transpile_hybrid_llm_success() -> None:
    fake = _FakeOllamaClient(mode="valid")
    app = create_app(ollama_client=fake)
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/transpile",
            json={"text": SAMPLE_SOP, "use_llm": True, "allow_fallback": False},
        )
    assert res.status_code == 200
    body = res.json()
    assert body["generation_mode"] == "hybrid_llm"
    assert body["llm_model"] == "llama3.1"
    assert body["attempts"] == 1
    assert body["mermaid_validation"]["valid"] is True
    assert 'N2{"Dokumen lengkap?"}' in body["mermaid_code"]


def test_transpile_deterministic_fallback_when_ollama_offline() -> None:
    app = create_app(ollama_client=_FakeOllamaClient(mode="offline"))
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/transpile",
            json={"text": SAMPLE_SOP, "use_llm": True, "allow_fallback": True},
        )
    assert res.status_code == 200
    body = res.json()
    assert body["generation_mode"] == "deterministic_fallback"
    assert body["used_fallback"] is True
    assert "OLLAMA_UNAVAILABLE" in body["fallback_reason"]
    assert body["mermaid_validation"]["valid"] is True


def test_mandatory_error_scenarios_1_to_5() -> None:
    # 1. Empty SOP -> 422 EMPTY_SOP_INPUT
    app_offline = create_app(ollama_client=_FakeOllamaClient(mode="offline"))
    with TestClient(app_offline) as client:
        r1 = client.post("/api/v1/transpile", json={"text": "   ", "use_llm": False})
        assert r1.status_code == 422
        assert r1.json()["error_code"] == "EMPTY_SOP_INPUT"

        # 2. Invalid SOP (symbols only) -> 422 INVALID_SOP_INPUT
        r2 = client.post("/api/v1/transpile", json={"text": "!!! ### 12345", "use_llm": False})
        assert r2.status_code == 422
        assert r2.json()["error_code"] == "INVALID_SOP_INPUT"

        # 3. Ollama unavailable with allow_fallback=False -> 503 OLLAMA_UNAVAILABLE
        r3 = client.post(
            "/api/v1/transpile",
            json={"text": SAMPLE_SOP, "use_llm": True, "allow_fallback": False},
        )
        assert r3.status_code == 503
        assert r3.json()["error_code"] == "OLLAMA_UNAVAILABLE"

    # 4. Model not available -> 503 MODEL_NOT_AVAILABLE
    app_missing = create_app(ollama_client=_FakeOllamaClient(mode="missing_model"))
    with TestClient(app_missing) as client:
        r4 = client.post(
            "/api/v1/transpile",
            json={"text": SAMPLE_SOP, "use_llm": True, "allow_fallback": False},
        )
        assert r4.status_code == 503
        assert r4.json()["error_code"] == "MODEL_NOT_AVAILABLE"

    # 5. Invalid LLM JSON -> 502 INVALID_LLM_JSON
    app_bad = create_app(ollama_client=_FakeOllamaClient(mode="bad_json"))
    with TestClient(app_bad) as client:
        r5 = client.post(
            "/api/v1/transpile",
            json={"text": SAMPLE_SOP, "use_llm": True, "allow_fallback": False},
        )
        assert r5.status_code == 502
        assert r5.json()["error_code"] == "INVALID_LLM_JSON"


def test_mandatory_error_scenarios_6_to_8_and_render_from_ir() -> None:
    app = create_app(ollama_client=_FakeOllamaClient(mode="offline"))
    with TestClient(app) as client:
        # 6. Mermaid syntax error via /api/v1/mermaid/validate
        r6 = client.post(
            "/api/v1/mermaid/validate",
            json={"mermaid_code": "flowchart TD\nA[Mulai\nA --> B"},
        )
        assert r6.status_code == 200
        assert r6.json()["valid"] is False
        assert r6.json()["errors"][0]["code"] == "UNBALANCED_DELIMITERS"

        # 7. Decision missing branch -> 422 INCOMPLETE_DECISION_BRANCH
        r7 = client.post(
            "/api/v1/mermaid/render-from-ir",
            json={
                "flowchart_ir": {
                    "metadata": {"title": "Broken", "direction": "TD"},
                    "nodes": [
                        {"id": "START", "type": "start", "label": "Mulai"},
                        {"id": "D1", "type": "decision", "label": "Valid?"},
                        {"id": "END", "type": "end", "label": "Selesai"},
                    ],
                    "edges": [
                        {"source": "START", "target": "D1"},
                        {"source": "D1", "target": "END", "condition": "Ya"},
                    ],
                }
            },
        )
        assert r7.status_code == 422
        assert r7.json()["error_code"] == "INCOMPLETE_DECISION_BRANCH"

        # 8. Dangling process node -> 422 DANGLING_PROCESS_NODE
        r8 = client.post(
            "/api/v1/mermaid/render-from-ir",
            json={
                "flowchart_ir": {
                    "metadata": {"title": "Dangling", "direction": "TD"},
                    "nodes": [
                        {"id": "START", "type": "start", "label": "Mulai"},
                        {"id": "P1", "type": "process", "label": "Langkah buntu"},
                        {"id": "END", "type": "end", "label": "Selesai"},
                    ],
                    "edges": [
                        {"source": "START", "target": "P1"},
                        {"source": "START", "target": "END"},
                    ],
                }
            },
        )
        assert r8.status_code == 422
        assert r8.json()["error_code"] == "DANGLING_PROCESS_NODE"

        # Valid render-from-ir with direction toggle
        r_ok = client.post(
            "/api/v1/mermaid/render-from-ir",
            json={
                "direction": "LR",
                "flowchart_ir": {
                    "metadata": {"title": "OK", "direction": "TD"},
                    "nodes": [
                        {"id": "START", "type": "start", "label": "Mulai"},
                        {"id": "P1", "type": "process", "label": "Proses utama"},
                        {"id": "END", "type": "end", "label": "Selesai"},
                    ],
                    "edges": [
                        {"source": "START", "target": "P1"},
                        {"source": "P1", "target": "END"},
                    ],
                },
            },
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["direction"] == "LR"
        assert r_ok.json()["mermaid_code"].startswith("flowchart LR\n")


def test_frontend_examples_and_nlp_alias_routes() -> None:
    app = create_app(ollama_client=_FakeOllamaClient(mode="offline"))
    with TestClient(app) as client:
        # Preset examples
        ex_res = client.get("/api/v1/examples")
        assert ex_res.status_code == 200
        assert len(ex_res.json()) >= 5

        # NLP alias endpoint
        alias_res = client.post("/api/v1/nlp/classify", json={"text": SAMPLE_SOP})
        assert alias_res.status_code == 200
        assert alias_res.json()["sentence_count"] >= 3

        # Frontend Web UI served at /
        home_res = client.get("/")
        assert home_res.status_code == 200
        assert "SOP-to-Flowchart Transpiler" in home_res.text

        js_res = client.get("/assets/app.js")
        css_res = client.get("/assets/styles.css")
        assert js_res.status_code == 200
        assert css_res.status_code == 200

        # Hugging Face Datasets overview & sample browser
        ds_res = client.get("/api/v1/datasets")
        assert ds_res.status_code == 200
        assert len(ds_res.json()["external_huggingface_datasets"]) >= 3

        samples_res = client.get("/api/v1/datasets/samples?source=prosedur_akademik&limit=5")
        assert samples_res.status_code == 200
        assert samples_res.json()["total"] >= 100
        assert len(samples_res.json()["items"]) == 5
