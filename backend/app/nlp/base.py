"""Abstract interface for 3-class Indonesian SOP sentence classifiers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.schemas.nlp import SOPLabel, VALID_SOP_LABELS


@dataclass(frozen=True)
class PredictionItem:
    """Single sentence prediction output from an NLP classifier."""

    raw_text: str
    preprocessed_text: str
    label: SOPLabel
    confidence: float
    probabilities: dict[SOPLabel, float]


def normalize_label(raw_label: str) -> SOPLabel:
    """Normalize a label string into one of the three canonical SOP labels."""
    cleaned = str(raw_label).strip().lower()
    mapping: dict[str, SOPLabel] = {
        "tindakan": "Tindakan",
        "action": "Tindakan",
        "proses": "Tindakan",
        "kondisi": "Kondisi",
        "condition": "Kondisi",
        "keputusan": "Kondisi",
        "informasi": "Informasi",
        "information": "Informasi",
        "info": "Informasi",
    }
    if cleaned not in mapping:
        raise ValueError(
            f"Label NLP tidak dikenali: '{raw_label}'. "
            f"Label yang valid: {', '.join(VALID_SOP_LABELS)}."
        )
    return mapping[cleaned]


class BaseSOPClassifier(ABC):
    """Common interface for IndoBERT, TF-IDF+SVM, and other SOP classifiers."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Human-readable identifier of the loaded model."""

    @property
    @abstractmethod
    def model_type(self) -> str:
        """Backend identifier (e.g., 'indobert', 'svm')."""

    @property
    @abstractmethod
    def is_ready(self) -> bool:
        """Whether the model is loaded and ready for inference."""

    @abstractmethod
    def predict_batch(self, sentences: list[str]) -> list[PredictionItem]:
        """Classify a list of segmented Indonesian SOP sentences."""

    def predict_one(self, sentence: str) -> PredictionItem:
        """Classify a single Indonesian SOP sentence."""
        return self.predict_batch([sentence])[0]
