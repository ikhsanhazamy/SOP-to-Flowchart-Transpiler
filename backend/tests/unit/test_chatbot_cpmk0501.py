"""Verification tests for Asesmen CPMK0501 chatbot assets (JSON, ML bot, and Colab notebook)."""

from __future__ import annotations

import ast
import importlib.util
import json
from pathlib import Path

import pytest

from app.core.config import PROJECT_ROOT

CHATBOT_DIR = PROJECT_ROOT / "research" / "chatbot_cpmk0501"
INTENTS_PATH = CHATBOT_DIR / "intents_sop_transpiler.json"
NOTEBOOK_PATH = CHATBOT_DIR / "Chatbot_SOP_Transpiler_CPMK0501.ipynb"
ML_MODULE_PATH = CHATBOT_DIR / "chatbot_ml.py"


def _load_chatbot_ml_module():
    spec = importlib.util.spec_from_file_location("chatbot_ml", ML_MODULE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    import sys
    sys.modules["chatbot_ml"] = module
    spec.loader.exec_module(module)
    return module


class TestChatbotCPMK0501:
    def test_intents_json_schema_and_balance(self) -> None:
        assert INTENTS_PATH.exists()
        data = json.loads(INTENTS_PATH.read_text(encoding="utf-8"))
        intents = data["intents"]
        assert len(intents) == 11

        seen_tags: set[str] = set()
        total_patterns = 0
        for item in intents:
            tag = item["tag"]
            assert tag not in seen_tags
            seen_tags.add(tag)
            assert len(item["patterns"]) >= 20
            assert len(item["responses"]) >= 3
            total_patterns += len(item["patterns"])

        assert total_patterns >= 220

    def test_ml_chatbot_trains_evaluates_and_responds(self) -> None:
        mod = _load_chatbot_ml_module()
        bot = mod.SOPChatbotML(INTENTS_PATH)
        metrics = bot.train_and_evaluate()

        assert metrics["num_intents"] == 11
        assert metrics["cv_accuracy"] >= 0.72
        assert metrics["holdout_accuracy"] >= 0.72

        r_greet = bot.respond("Halo selamat pagi", deterministic=True)
        assert r_greet.tag == "salam"
        assert not r_greet.is_fallback

        r_ollama = bot.respond("Kenapa muncul error koneksi Ollama terputus?", deterministic=True)
        assert r_ollama.tag == "troubleshooting"

        r_mermaid = bot.respond("Bagaimana bentuk node decision di Mermaid.js?", deterministic=True)
        assert r_mermaid.tag == "sintaks_mermaid"

        r_oov = bot.respond("Siapa pemenang piala dunia sepak bola tahun depan?", deterministic=True)
        assert r_oov.is_fallback is True
        assert r_oov.tag == "fallback"

    def test_colab_notebook_valid_json_and_python_syntax(self) -> None:
        assert NOTEBOOK_PATH.exists()
        nb = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))
        assert nb["nbformat"] == 4
        assert len(nb["cells"]) >= 12

        code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
        assert len(code_cells) >= 10

        for idx, cell in enumerate(code_cells):
            src = "".join(cell["source"])
            py_lines = [
                f"# MAGIC: {ln}" if ln.lstrip().startswith("!") else ln
                for ln in src.splitlines()
            ]
            try:
                ast.parse("\n".join(py_lines))
            except SyntaxError as exc:
                pytest.fail(f"SyntaxError pada code cell #{idx}: {exc}")
