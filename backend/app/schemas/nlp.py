"""Schemas for SOP text preprocessing and 3-class NLP classification."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SOPLabel = Literal["Tindakan", "Kondisi", "Informasi"]
VALID_SOP_LABELS: tuple[SOPLabel, ...] = ("Tindakan", "Kondisi", "Informasi")


class NLPClassifyRequest(BaseModel):
    """Request payload for classifying an Indonesian SOP text."""

    text: str = Field(..., description="Teks SOP berbahasa Indonesia.")
    model_backend: Literal["auto", "indobert", "svm"] | None = Field(
        default=None,
        description="Override backend model NLP opsional (auto, indobert, svm).",
    )


class SentenceClassification(BaseModel):
    """Classification output for a single segmented SOP sentence/step."""

    sentence_id: int = Field(..., ge=1, description="Nomor urut kalimat dimulai dari 1.")
    raw_text: str = Field(..., description="Teks kalimat asli hasil segmentasi.")
    preprocessed_text: str = Field(
        ...,
        description="Teks setelah case folding, punctuation removal, stopword removal, dan stemming Sastrawi.",
    )
    label: SOPLabel = Field(..., description="Prediksi kategori kalimat SOP.")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Skor kepercayaan prediksi utama.")
    probabilities: dict[SOPLabel, float] = Field(
        ...,
        description="Distribusi probabilitas untuk ketiga kelas (Tindakan, Kondisi, Informasi).",
    )


class NLPClassifyResponse(BaseModel):
    """Response payload for /api/v1/classify."""

    model_name: str = Field(..., description="Nama model NLP yang digunakan.")
    model_type: str = Field(..., description="Tipe backend model (indobert / svm).")
    sentence_count: int = Field(..., ge=1, description="Jumlah kalimat teridentifikasi.")
    label_summary: dict[SOPLabel, int] = Field(
        ...,
        description="Ringkasan jumlah kalimat untuk setiap kelas.",
    )
    sentences: list[SentenceClassification]
