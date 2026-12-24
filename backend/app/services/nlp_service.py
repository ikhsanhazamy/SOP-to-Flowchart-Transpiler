"""Service layer for SOP text segmentation and 3-class NLP classification."""

from __future__ import annotations

from typing import Literal

from app.core.config import Settings
from app.nlp.registry import NLPModelRegistry
from app.preprocessing.splitter import split_sop_sentences
from app.schemas.nlp import (
    NLPClassifyResponse,
    SOPLabel,
    SentenceClassification,
    VALID_SOP_LABELS,
)


class NLPClassificationService:
    """Segments raw SOP text and classifies each sentence into Tindakan/Kondisi/Informasi."""

    def __init__(self, settings: Settings, registry: NLPModelRegistry) -> None:
        self.settings = settings
        self.registry = registry

    def classify_sop(
        self,
        text: str,
        *,
        model_backend: Literal["auto", "indobert", "svm"] | None = None,
    ) -> NLPClassifyResponse:
        sentences = split_sop_sentences(
            text,
            min_chars=self.settings.sop_min_chars,
            max_chars=self.settings.sop_max_chars,
        )
        classifier = self.registry.get_classifier(backend=model_backend)
        predictions = classifier.predict_batch(sentences)

        summary: dict[SOPLabel, int] = {lbl: 0 for lbl in VALID_SOP_LABELS}
        items: list[SentenceClassification] = []

        for idx, pred in enumerate(predictions, start=1):
            summary[pred.label] += 1
            items.append(
                SentenceClassification(
                    sentence_id=idx,
                    raw_text=pred.raw_text,
                    preprocessed_text=pred.preprocessed_text,
                    label=pred.label,
                    confidence=pred.confidence,
                    probabilities=pred.probabilities,
                )
            )

        return NLPClassifyResponse(
            model_name=classifier.model_name,
            model_type=classifier.model_type,
            sentence_count=len(items),
            label_summary=summary,
            sentences=items,
        )
