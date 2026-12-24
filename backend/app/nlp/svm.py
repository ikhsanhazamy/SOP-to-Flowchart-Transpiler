"""TF-IDF + Calibrated Linear SVM classifier for Indonesian SOP sentences."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from app.core.exceptions import ModelNotAvailableError
from app.nlp.base import BaseSOPClassifier, PredictionItem, normalize_label
from app.preprocessing.cleaner import IndonesianTextPreprocessor
from app.schemas.nlp import SOPLabel, VALID_SOP_LABELS


def _build_svm_pipeline(
    random_state: int = 42,
    *,
    use_char_ngrams: bool = True,
) -> Pipeline:
    """Create the TF-IDF (Word + optional Char-WB) + Calibrated LinearSVC pipeline."""
    base_svc = LinearSVC(
        C=1.0,
        class_weight="balanced",
        random_state=random_state,
    )
    calibrated_svc = CalibratedClassifierCV(
        estimator=base_svc,
        method="sigmoid",
        cv=3,
    )

    if use_char_ngrams:
        vectorizer: FeatureUnion | TfidfVectorizer = FeatureUnion(
            transformer_list=[
                (
                    "word_tfidf",
                    TfidfVectorizer(
                        ngram_range=(1, 2),
                        sublinear_tf=True,
                        min_df=1,
                        max_features=5000,
                    ),
                ),
                (
                    "char_tfidf",
                    TfidfVectorizer(
                        analyzer="char_wb",
                        ngram_range=(3, 5),
                        sublinear_tf=True,
                        min_df=1,
                        max_features=10000,
                    ),
                ),
            ]
        )
    else:
        vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            sublinear_tf=True,
            min_df=1,
            max_features=5000,
        )

    return Pipeline(
        steps=[
            ("tfidf", vectorizer),
            ("clf", calibrated_svc),
        ]
    )


class TFIDFSVMClassifier(BaseSOPClassifier):
    """Indonesian SOP 3-class classifier powered by Sastrawi + TF-IDF + Linear SVM."""

    def __init__(
        self,
        *,
        preserve_logic_words: bool = True,
        use_char_ngrams: bool = True,
        add_bos_token: bool = True,
        pipeline: Pipeline | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.preserve_logic_words = preserve_logic_words
        self.use_char_ngrams = use_char_ngrams
        self.add_bos_token = add_bos_token
        self.preprocessor = IndonesianTextPreprocessor(
            preserve_logic_words=preserve_logic_words
        )
        self._pipeline: Pipeline | None = pipeline
        self.metadata: dict[str, Any] = metadata or {}

    def _format_feature_text(self, processed_text: str) -> str:
        """Optionally prepend a sentence-start boundary token (__bos__)."""
        if self.add_bos_token and processed_text.strip():
            return f"__bos__ {processed_text}"
        return processed_text

    @property
    def model_name(self) -> str:
        return self.metadata.get("model_name", "tfidf-linear-svm-sastrawi")

    @property
    def model_type(self) -> str:
        return "svm"

    @property
    def is_ready(self) -> bool:
        return self._pipeline is not None

    @staticmethod
    def load_dataset(dataset_path: Path) -> pd.DataFrame:
        """Load and validate the 3-class SOP CSV dataset."""
        if not dataset_path.exists():
            raise FileNotFoundError(f"Dataset SOP tidak ditemukan di: {dataset_path}")

        df = pd.read_csv(dataset_path)
        expected_cols = {"Teks", "Label"}
        if not expected_cols.issubset(df.columns):
            raise ValueError(
                f"Kolom dataset harus memuat {expected_cols}, ditemukan {set(df.columns)}."
            )

        cleaned = df[["Teks", "Label"]].dropna().copy()
        cleaned["Teks"] = cleaned["Teks"].astype(str).str.strip()
        cleaned["Label"] = cleaned["Label"].astype(str).map(normalize_label)
        cleaned = cleaned[cleaned["Teks"].str.len() > 0].reset_index(drop=True)
        return cleaned

    def train_and_evaluate(
        self,
        dataset_path: Path,
        *,
        test_size: float = 0.2,
        n_splits: int = 5,
        random_state: int = 42,
    ) -> dict[str, Any]:
        """Evaluate via Stratified K-Fold CV + holdout split, then fit on full dataset."""
        df = self.load_dataset(dataset_path)
        raw_texts = df["Teks"].tolist()
        labels = df["Label"].tolist()
        processed_texts = self.preprocessor.preprocess_batch(raw_texts)
        feature_texts = [self._format_feature_text(t) for t in processed_texts]

        # 1. Stratified K-Fold Cross-Validation (robust for 100-row dataset)
        skf = StratifiedKFold(
            n_splits=n_splits, shuffle=True, random_state=random_state
        )
        cv_pipeline = _build_svm_pipeline(
            random_state=random_state, use_char_ngrams=self.use_char_ngrams
        )
        cv_preds = cross_val_predict(cv_pipeline, feature_texts, labels, cv=skf)

        cv_metrics = self._compute_metrics(labels, cv_preds)

        # 2. Stratified Holdout Evaluation (80/20)
        x_train, x_test, y_train, y_test = train_test_split(
            feature_texts,
            labels,
            test_size=test_size,
            stratify=labels,
            random_state=random_state,
        )
        holdout_pipeline = _build_svm_pipeline(
            random_state=random_state, use_char_ngrams=self.use_char_ngrams
        )
        holdout_pipeline.fit(x_train, y_train)
        holdout_preds = holdout_pipeline.predict(x_test)
        holdout_metrics = self._compute_metrics(y_test, holdout_preds)

        # 3. Fit final production artifact on all validated dataset samples
        final_pipeline = _build_svm_pipeline(
            random_state=random_state, use_char_ngrams=self.use_char_ngrams
        )
        final_pipeline.fit(feature_texts, labels)
        self._pipeline = final_pipeline

        label_dist = {
            lbl: int(sum(1 for y in labels if y == lbl)) for lbl in VALID_SOP_LABELS
        }
        self.metadata = {
            "model_name": (
                "tfidf-word-char-linear-svm-sastrawi"
                if self.use_char_ngrams
                else "tfidf-word-linear-svm-sastrawi"
            ),
            "preserve_logic_words": self.preserve_logic_words,
            "use_char_ngrams": self.use_char_ngrams,
            "add_bos_token": self.add_bos_token,
            "dataset_path": str(dataset_path),
            "dataset_size": len(df),
            "label_distribution": label_dist,
            "random_state": random_state,
            "cross_validation": {
                "n_splits": n_splits,
                **cv_metrics,
            },
            "holdout_split": {
                "test_size": test_size,
                "train_samples": len(x_train),
                "test_samples": len(x_test),
                **holdout_metrics,
            },
        }
        return self.metadata

    @staticmethod
    def _compute_metrics(
        y_true: list[str] | np.ndarray,
        y_pred: list[str] | np.ndarray,
    ) -> dict[str, Any]:
        labels_order = list(VALID_SOP_LABELS)
        cm = confusion_matrix(y_true, y_pred, labels=labels_order)
        report = classification_report(
            y_true,
            y_pred,
            labels=labels_order,
            output_dict=True,
            zero_division=0,
        )
        return {
            "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
            "macro_precision": round(
                float(
                    precision_score(
                        y_true, y_pred, average="macro", zero_division=0
                    )
                ),
                4,
            ),
            "macro_recall": round(
                float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
                4,
            ),
            "macro_f1": round(
                float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
                4,
            ),
            "weighted_f1": round(
                float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
                4,
            ),
            "labels_order": labels_order,
            "confusion_matrix": cm.tolist(),
            "per_class": {
                lbl: {
                    "precision": round(float(report[lbl]["precision"]), 4),
                    "recall": round(float(report[lbl]["recall"]), 4),
                    "f1_score": round(float(report[lbl]["f1-score"]), 4),
                    "support": int(report[lbl]["support"]),
                }
                for lbl in labels_order
            },
        }

    def save(self, model_path: Path) -> Path:
        """Persist trained SVM pipeline and metadata to disk."""
        if self._pipeline is None:
            raise ModelNotAvailableError(
                "Model SVM belum dilatih sehingga tidak dapat disimpan."
            )
        model_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "pipeline": self._pipeline,
            "preserve_logic_words": self.preserve_logic_words,
            "use_char_ngrams": self.use_char_ngrams,
            "add_bos_token": self.add_bos_token,
            "metadata": self.metadata,
        }
        joblib.dump(payload, model_path)
        return model_path

    @classmethod
    def load(cls, model_path: Path) -> "TFIDFSVMClassifier":
        """Load a persisted TF-IDF + SVM classifier artifact."""
        if not model_path.exists():
            raise ModelNotAvailableError(
                f"Artefak model TF-IDF+SVM tidak ditemukan di '{model_path}'.",
                details={"model_path": str(model_path)},
            )
        payload = joblib.load(model_path)
        if not isinstance(payload, dict) or "pipeline" not in payload:
            raise ModelNotAvailableError(
                f"Format artefak model SVM di '{model_path}' tidak valid.",
                details={"model_path": str(model_path)},
            )
        return cls(
            preserve_logic_words=payload.get("preserve_logic_words", True),
            use_char_ngrams=payload.get("use_char_ngrams", True),
            add_bos_token=payload.get("add_bos_token", True),
            pipeline=payload["pipeline"],
            metadata=payload.get("metadata", {}),
        )

    def predict_batch(self, sentences: list[str]) -> list[PredictionItem]:
        """Classify a batch of raw Indonesian SOP sentences."""
        if self._pipeline is None:
            raise ModelNotAvailableError("Model TF-IDF+SVM belum dimuat.")
        if not sentences:
            return []

        processed = self.preprocessor.preprocess_batch(sentences)
        # Fallback to case-folded/punctuation-cleaned text if stemming yields empty string
        safe_inputs = [
            self._format_feature_text(
                proc
                if proc.strip()
                else self.preprocessor.remove_punctuation(
                    self.preprocessor.case_fold(raw)
                )
            )
            for raw, proc in zip(sentences, processed)
        ]

        proba_matrix = self._pipeline.predict_proba(safe_inputs)
        classes = [normalize_label(c) for c in self._pipeline.classes_]

        results: list[PredictionItem] = []
        for raw, proc, row_probs in zip(sentences, processed, proba_matrix):
            prob_map: dict[SOPLabel, float] = {lbl: 0.0 for lbl in VALID_SOP_LABELS}
            for cls_lbl, prob in zip(classes, row_probs):
                prob_map[cls_lbl] = round(float(prob), 4)

            best_label = max(prob_map, key=lambda k: prob_map[k])
            best_conf = prob_map[best_label]
            results.append(
                PredictionItem(
                    raw_text=raw,
                    preprocessed_text=proc,
                    label=best_label,
                    confidence=best_conf,
                    probabilities=prob_map,
                )
            )
        return results
