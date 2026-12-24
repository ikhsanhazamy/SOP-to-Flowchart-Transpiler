"""Model registry selecting the best available compatible NLP classifier."""

from __future__ import annotations

import logging
from typing import Literal

from app.core.config import Settings
from app.core.exceptions import ModelNotAvailableError
from app.nlp.base import BaseSOPClassifier
from app.nlp.indobert import IndoBERTSOPClassifier, is_indobert_artifact_available
from app.nlp.svm import TFIDFSVMClassifier

logger = logging.getLogger(__name__)


class NLPModelRegistry:
    """Manages loading and caching of NLP SOP classifiers.

    Selection policy for 'auto':
    1. Prefer fine-tuned IndoBERT if a compatible artifact is present at
       `settings.indobert_model_path` and dependencies are available.
    2. Otherwise load the trained TF-IDF + SVM artifact at `settings.svm_model_path`.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._cache: dict[str, BaseSOPClassifier] = {}
        self._active_backend: str | None = None

    @property
    def indobert_artifact_available(self) -> bool:
        return is_indobert_artifact_available(
            self.settings.resolve_path(self.settings.indobert_model_path)
        )

    @property
    def svm_artifact_available(self) -> bool:
        return self.settings.resolve_path(self.settings.svm_model_path).exists()

    def get_classifier(
        self,
        backend: Literal["auto", "indobert", "svm"] | None = None,
    ) -> BaseSOPClassifier:
        """Return a loaded classifier matching the requested or configured backend."""
        target = backend or self.settings.nlp_model_backend

        if target == "indobert":
            return self._get_or_load_indobert()

        if target == "svm":
            return self._get_or_load_svm()

        # target == "auto"
        if "indobert" in self._cache:
            self._active_backend = "indobert"
            return self._cache["indobert"]

        if self.indobert_artifact_available:
            try:
                clf = self._get_or_load_indobert()
                self._active_backend = "indobert"
                return clf
            except ModelNotAvailableError as exc:
                logger.warning(
                    "Artefak IndoBERT terdeteksi namun tidak dapat dimuat (%s). "
                    "Beralih ke model TF-IDF+SVM.",
                    exc.message,
                )

        clf = self._get_or_load_svm()
        self._active_backend = "svm"
        return clf

    def _get_or_load_indobert(self) -> BaseSOPClassifier:
        if "indobert" not in self._cache:
            model_dir = self.settings.resolve_path(self.settings.indobert_model_path)
            logger.info("Memuat model IndoBERT dari %s", model_dir)
            self._cache["indobert"] = IndoBERTSOPClassifier(
                model_dir,
                preserve_logic_words=self.settings.preserve_logic_stopwords,
            )
        return self._cache["indobert"]

    def _get_or_load_svm(self) -> BaseSOPClassifier:
        if "svm" not in self._cache:
            svm_path = self.settings.resolve_path(self.settings.svm_model_path)
            logger.info("Memuat model TF-IDF+SVM dari %s", svm_path)
            self._cache["svm"] = TFIDFSVMClassifier.load(svm_path)
        return self._cache["svm"]

    def get_active_classifier_if_loaded(self) -> BaseSOPClassifier | None:
        if self._active_backend and self._active_backend in self._cache:
            return self._cache[self._active_backend]
        return None
