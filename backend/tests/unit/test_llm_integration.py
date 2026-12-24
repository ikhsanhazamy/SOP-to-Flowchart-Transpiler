"""Unit tests for OllamaClient and LLMSOPStructurer (retry, repair, and error handling)."""

from __future__ import annotations

import json

import httpx
import pytest

from app.core.exceptions import (
    InvalidLLMOutputError,
    ModelNotAvailableError,
    OllamaUnavailableError,
)
from app.llm.ollama_client import OllamaClient
from app.llm.structurer import LLMSOPStructurer, extract_json_object
from app.parser.logical_parser import SOPLogicalParser
from app.schemas.nlp import SOPLabel, SentenceClassification


def _make_sample_sentences() -> list[SentenceClassification]:
    def s(sid: int, text: str, label: SOPLabel) -> SentenceClassification:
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

    return [
        s(1, "Periksa kelengkapan dokumen pemohon.", "Tindakan"),
        s(2, "Jika dokumen tidak lengkap, kembalikan dokumen dan periksa kembali.", "Kondisi"),
        s(3, "Jika dokumen lengkap, verifikasi identitas.", "Kondisi"),
        s(4, "Jam pelayanan adalah pukul 08.00 sampai 16.00.", "Informasi"),
    ]


VALID_IR_JSON = json.dumps(
    {
        "metadata": {"title": "SOP Verifikasi Dokumen", "direction": "TD"},
        "nodes": [
            {"id": "start", "type": "start", "label": "Mulai", "source_sentence_ids": [], "nlp_label": None},
            {"id": "step_1", "type": "process", "label": "Periksa kelengkapan dokumen", "source_sentence_ids": [1], "nlp_label": "Tindakan"},
            {"id": "dec_1", "type": "decision", "label": "Dokumen lengkap?", "source_sentence_ids": [2, 3], "nlp_label": "Kondisi"},
            {"id": "step_2", "type": "process", "label": "Kembalikan dokumen ke pemohon", "source_sentence_ids": [2], "nlp_label": "Kondisi"},
            {"id": "step_3", "type": "process", "label": "Verifikasi identitas pemohon", "source_sentence_ids": [3], "nlp_label": "Kondisi"},
            {"id": "end", "type": "end", "label": "Selesai", "source_sentence_ids": [], "nlp_label": None},
        ],
        "edges": [
            {"source": "start", "target": "step_1", "condition": None},
            {"source": "step_1", "target": "dec_1", "condition": None},
            {"source": "dec_1", "target": "step_2", "condition": "Tidak"},
            {"source": "step_2", "target": "step_1", "condition": None},
            {"source": "dec_1", "target": "step_3", "condition": "Ya"},
            {"source": "step_3", "target": "end", "condition": None},
        ],
        "info_notes": [
            {"sentence_id": 4, "text": "Jam pelayanan adalah pukul 08.00 sampai 16.00.", "nlp_label": "Informasi"}
        ],
    },
    ensure_ascii=False,
)

BROKEN_DECISION_IR_JSON = json.dumps(
    {
        "metadata": {"title": "SOP Broken", "direction": "TD"},
        "nodes": [
            {"id": "start", "type": "start", "label": "Mulai"},
            {"id": "dec_1", "type": "decision", "label": "Dokumen lengkap?"},
            {"id": "step_1", "type": "process", "label": "Verifikasi identitas"},
            {"id": "end", "type": "end", "label": "Selesai"},
        ],
        "edges": [
            {"source": "start", "target": "dec_1", "condition": None},
            {"source": "dec_1", "target": "step_1", "condition": "Ya"},
            {"source": "step_1", "target": "end", "condition": None},
        ],
    }
)

DANGLING_PROCESS_IR_JSON = json.dumps(
    {
        "metadata": {"title": "SOP Dangling", "direction": "TD"},
        "nodes": [
            {"id": "start", "type": "start", "label": "Mulai"},
            {"id": "dec_1", "type": "decision", "label": "Dokumen lengkap?"},
            {"id": "step_ok", "type": "process", "label": "Verifikasi identitas"},
            {"id": "step_dead", "type": "process", "label": "Kembalikan dokumen tanpa lanjutan"},
            {"id": "end", "type": "end", "label": "Selesai"},
        ],
        "edges": [
            {"source": "start", "target": "dec_1", "condition": None},
            {"source": "dec_1", "target": "step_ok", "condition": "Ya"},
            {"source": "dec_1", "target": "step_dead", "condition": "Tidak"},
            {"source": "step_ok", "target": "end", "condition": None},
        ],
    }
)


class TestOllamaClient:
    def test_health_check_reachable_and_model_present(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            assert request.url.path == "/api/tags"
            return httpx.Response(
                200,
                json={"models": [{"name": "llama3.1:latest"}, {"name": "nomic-embed-text:latest"}]},
            )

        client = OllamaClient(model="llama3.1", transport=httpx.MockTransport(handler))
        status = client.check_health()
        assert status.reachable is True
        assert status.model_available is True
        assert status.error is None

    def test_health_check_reachable_but_model_missing(self) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"models": [{"name": "qwen2.5:7b"}]})

        client = OllamaClient(model="llama3.1", transport=httpx.MockTransport(handler))
        status = client.check_health()
        assert status.reachable is True
        assert status.model_available is False
        assert status.error is not None and "ollama pull llama3.1" in status.error

    def test_health_check_unreachable(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("Connection refused", request=request)

        client = OllamaClient(model="llama3.1", transport=httpx.MockTransport(handler))
        status = client.check_health()
        assert status.reachable is False
        assert status.model_available is False

    def test_chat_json_connection_error_raises_ollama_unavailable(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("Connection refused", request=request)

        client = OllamaClient(model="llama3.1", transport=httpx.MockTransport(handler))
        with pytest.raises(OllamaUnavailableError) as exc_info:
            client.chat_json([{"role": "user", "content": "hi"}])
        assert exc_info.value.error_code == "OLLAMA_UNAVAILABLE"
        assert exc_info.value.status_code == 503

    def test_chat_json_404_raises_model_not_available(self) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(404, json={"error": "model 'llama3.1' not found"})

        client = OllamaClient(model="llama3.1", transport=httpx.MockTransport(handler))
        with pytest.raises(ModelNotAvailableError) as exc_info:
            client.chat_json([{"role": "user", "content": "hi"}])
        assert exc_info.value.error_code == "MODEL_NOT_AVAILABLE"
        assert exc_info.value.status_code == 503


class TestLLMSOPStructurer:
    @pytest.fixture
    def sample_inputs(self):
        sentences = _make_sample_sentences()
        parse_res = SOPLogicalParser().parse(sentences, title="SOP Verifikasi")
        return sentences, parse_res

    def test_extract_json_strips_markdown_fences(self) -> None:
        fenced = f"```json\n{VALID_IR_JSON}\n```"
        obj = extract_json_object(fenced)
        assert obj["metadata"]["title"] == "SOP Verifikasi Dokumen"

    def test_happy_path_attempt_1(self, sample_inputs) -> None:
        sentences, parse_res = sample_inputs

        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"message": {"content": VALID_IR_JSON}})

        client = OllamaClient(model="llama3.1", transport=httpx.MockTransport(handler))
        structurer = LLMSOPStructurer(client, max_retries=3)

        result = structurer.structure(
            raw_sop_text="Periksa dokumen...",
            nlp_sentences=sentences,
            parse_result=parse_res,
            nlp_model="tfidf-word-char-linear-svm-sastrawi",
        )
        assert result.attempts == 1
        assert result.used_fallback is False
        assert result.validation.valid is True
        assert result.ir.metadata.generation_mode == "hybrid_llm"
        assert result.ir.metadata.llm_model == "llama3.1"

    def test_invalid_json_triggers_repair_and_succeeds_on_attempt_2(self, sample_inputs) -> None:
        sentences, parse_res = sample_inputs
        calls = {"n": 0}
        captured_messages: list[list[dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            body = json.loads(request.content.decode("utf-8"))
            captured_messages.append(body["messages"])
            if calls["n"] == 1:
                return httpx.Response(200, json={"message": {"content": "{not valid json"}})
            return httpx.Response(200, json={"message": {"content": VALID_IR_JSON}})

        client = OllamaClient(model="llama3.1", transport=httpx.MockTransport(handler))
        structurer = LLMSOPStructurer(client, max_retries=3)

        result = structurer.structure(
            raw_sop_text="Periksa dokumen...",
            nlp_sentences=sentences,
            parse_result=parse_res,
        )
        assert result.attempts == 2
        assert len(result.repair_history) == 1
        assert result.validation.valid is True
        assert "GAGAL validasi" in captured_messages[1][-1]["content"]

    def test_broken_decision_and_dangling_process_repaired_on_retry(self, sample_inputs) -> None:
        sentences, parse_res = sample_inputs
        replies = [BROKEN_DECISION_IR_JSON, DANGLING_PROCESS_IR_JSON, VALID_IR_JSON]
        idx = {"i": 0}

        def handler(_request: httpx.Request) -> httpx.Response:
            content = replies[idx["i"]]
            idx["i"] += 1
            return httpx.Response(200, json={"message": {"content": content}})

        client = OllamaClient(model="llama3.1", transport=httpx.MockTransport(handler))
        structurer = LLMSOPStructurer(client, max_retries=3)

        result = structurer.structure(
            raw_sop_text="Periksa dokumen...",
            nlp_sentences=sentences,
            parse_result=parse_res,
        )
        assert result.attempts == 3
        assert result.validation.valid is True
        assert "INCOMPLETE_DECISION_BRANCH" in result.repair_history[0]
        assert "DANGLING_PROCESS_NODE" in result.repair_history[1]

    def test_exhausted_retries_raises_invalid_llm_output_502(self, sample_inputs) -> None:
        sentences, parse_res = sample_inputs

        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"message": {"content": "bukan json sama sekali"}})

        client = OllamaClient(model="llama3.1", transport=httpx.MockTransport(handler))
        structurer = LLMSOPStructurer(client, max_retries=2)

        with pytest.raises(InvalidLLMOutputError) as exc_info:
            structurer.structure(
                raw_sop_text="Periksa dokumen...",
                nlp_sentences=sentences,
                parse_result=parse_res,
            )
        assert exc_info.value.error_code == "INVALID_LLM_JSON"
        assert exc_info.value.status_code == 502
        assert exc_info.value.details["attempts"] == 2

    def test_explicit_fallback_returns_validated_draft_ir_when_ollama_down(
        self, sample_inputs
    ) -> None:
        sentences, parse_res = sample_inputs

        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("Connection refused", request=request)

        client = OllamaClient(model="llama3.1", transport=httpx.MockTransport(handler))
        structurer = LLMSOPStructurer(client, max_retries=2)

        result = structurer.structure(
            raw_sop_text="Periksa dokumen...",
            nlp_sentences=sentences,
            parse_result=parse_res,
            allow_fallback=True,
        )
        assert result.used_fallback is True
        assert result.fallback_reason is not None and "OLLAMA_UNAVAILABLE" in result.fallback_reason
        assert result.validation.valid is True
        assert result.ir.metadata.generation_mode == "logical_parser"
