"""Fine-tuned IndoBERT (indobenchmark/indobert-base-p1) SOP classifier loader."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.exceptions import ModelNotAvailableError
from app.nlp.base import BaseSOPClassifier, PredictionItem, normalize_label
from app.preprocessing.cleaner import IndonesianTextPreprocessor
from app.schemas.nlp import SOPLabel, VALID_SOP_LABELS


def is_indobert_artifact_available(model_dir: Path) -> bool:
    """Check whether a local fine-tuned IndoBERT directory contains valid weight files."""
    if not model_dir.exists() or not model_dir.is_dir():
        return False
    config_file = model_dir / "config.json"
    has_weights = (
        (model_dir / "model.safetensors").exists()
        or (model_dir / "pytorch_model.bin").exists()
    )
    return config_file.exists() and has_weights


class IndoBERTSOPClassifier(BaseSOPClassifier):
    """Loader and inference wrapper for a fine-tuned IndoBERT 3-class SOP model.

    Note:
        Transformer models (IndoBERT) achieve optimal contextual representation on
        raw/lightly normalized Indonesian text rather than aggressively stemmed text.
        Sastrawi preprocessing is still computed and returned alongside predictions
        for inspection and academic comparability.
    """

    def __init__(
        self,
        model_dir: Path,
        *,
        preserve_logic_words: bool = True,
        max_length: int = 128,
    ) -> None:
        self.model_dir = model_dir
        self.max_length = max_length
        self.preprocessor = IndonesianTextPreprocessor(
            preserve_logic_words=preserve_logic_words
        )
        self._tokenizer: Any = None
        self._model: Any = None
        self._torch: Any = None
        self._device: str = "cpu"
        self._id2label: dict[int, SOPLabel] = {}
        self._load_model()

    def _load_model(self) -> None:
        if not is_indobert_artifact_available(self.model_dir):
            raise ModelNotAvailableError(
                f"Artefak model IndoBERT hasil fine-tuning tidak ditemukan di '{self.model_dir}'.",
                details={
                    "model_dir": str(self.model_dir),
                    "expected_files": [
                        "config.json",
                        "model.safetensors atau pytorch_model.bin",
                    ],
                },
            )

        try:
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
        except ImportError as exc:
            raise ModelNotAvailableError(
                "Dependensi PyTorch/Transformers belum terpasang untuk memuat IndoBERT. "
                "Pasang melalui: pip install -r requirements-indobert.txt",
                details={"missing_dependency": str(exc)},
            ) from exc

        config_data = json.loads((self.model_dir / "config.json").read_text(encoding="utf-8"))
        raw_id2label = config_data.get("id2label", {})
        if len(raw_id2label) != 3:
            raise ModelNotAvailableError(
                "Artefak IndoBERT tidak kompatibel: jumlah label harus 3 (Tindakan, Kondisi, Informasi).",
                details={"id2label": raw_id2label},
            )

        parsed_map: dict[int, SOPLabel] = {}
        try:
            for k, v in raw_id2label.items():
                parsed_map[int(k)] = normalize_label(v)
        except ValueError as exc:
            raise ModelNotAvailableError(
                f"Mapping label pada config.json IndoBERT tidak kompatibel: {exc}",
                details={"id2label": raw_id2label},
            ) from exc

        self._torch = torch
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self._tokenizer = AutoTokenizer.from_pretrained(str(self.model_dir))
        self._model = AutoModelForSequenceClassification.from_pretrained(
            str(self.model_dir)
        )
        self._model.to(self._device)
        self._model.eval()
        self._id2label = parsed_map

    @property
    def model_name(self) -> str:
        return f"indobert-finetuned ({self.model_dir.name})"

    @property
    def model_type(self) -> str:
        return "indobert"

    @property
    def is_ready(self) -> bool:
        return self._model is not None and self._tokenizer is not None

    def predict_batch(self, sentences: list[str]) -> list[PredictionItem]:
        if not self.is_ready:
            raise ModelNotAvailableError("Model IndoBERT belum dimuat.")
        if not sentences:
            return []

        encoded = self._tokenizer(
            sentences,
            padding=True,
            truncation=True,
            max_length=self.max_length,
            return_tensors="pt",
        )
        encoded = {k: v.to(self._device) for k, v in encoded.items()}

        with self._torch.no_grad():
            logits = self._model(**encoded).logits
            probs = self._torch.softmax(logits, dim=-1).cpu().tolist()

        processed_batch = self.preprocessor.preprocess_batch(sentences)
        results: list[PredictionItem] = []

        for raw, proc, row_probs in zip(sentences, processed_batch, probs):
            prob_map: dict[SOPLabel, float] = {lbl: 0.0 for lbl in VALID_SOP_LABELS}
            for idx, prob in enumerate(row_probs):
                lbl = self._id2label[idx]
                prob_map[lbl] = round(float(prob), 4)

            best_label = max(prob_map, key=lambda k: prob_map[k])
            results.append(
                PredictionItem(
                    raw_text=raw,
                    preprocessed_text=proc,
                    label=best_label,
                    confidence=prob_map[best_label],
                    probabilities=prob_map,
                )
            )
        return results
