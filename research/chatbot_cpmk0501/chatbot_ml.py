"""Chatbot Basic Machine Learning (TF-IDF + Multinomial Naive Bayes)
untuk Tema AI Agen NLP: SOP-to-Flowchart Transpiler (Asesmen CPMK0501).

Dapat dijalankan langsung dari terminal:
    python research/chatbot_cpmk0501/chatbot_ml.py
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from Sastrawi.Stemmer.StemmerFactory import StemmerFactory
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

DEFAULT_INTENTS_PATH = Path(__file__).resolve().parent / "intents_sop_transpiler.json"
FALLBACK_RESPONSE = (
    "Maaf, saya belum cukup yakin memahami pertanyaan Anda. "
    "Coba tanyakan seputar cara pakai SOP-to-Flowchart Transpiler, format SOP, "
    "label Tindakan/Kondisi/Informasi, sintaks Mermaid.js, atau troubleshooting error."
)


@dataclass(frozen=True)
class ChatReply:
    """Structured chatbot reply with predicted intent and confidence."""

    user_text: str
    preprocessed_text: str
    tag: str
    confidence: float
    response: str
    is_fallback: bool


FILLER_STOPWORDS = frozenset(
    {
        "yang",
        "di",
        "ke",
        "dari",
        "ini",
        "itu",
        "dan",
        "atau",
        "untuk",
        "pada",
        "dengan",
        "adalah",
        "ya",
        "dong",
        "sih",
        "nih",
        "kok",
        "deh",
        "aja",
        "saja",
        "nya",
        "kah",
    }
)


class SOPChatbotML:
    """Indonesian intent-based chatbot using Sastrawi + TF-IDF + Multinomial Naive Bayes."""

    def __init__(
        self,
        intents_path: Path = DEFAULT_INTENTS_PATH,
        *,
        confidence_threshold: float = 0.22,
        random_state: int = 42,
    ) -> None:
        self.intents_path = Path(intents_path)
        self.confidence_threshold = confidence_threshold
        self.random_state = random_state

        self._stemmer = StemmerFactory().create_stemmer()
        self._stem_cache: dict[str, str] = {}
        self._responses: dict[str, list[str]] = {}
        self._pipeline: Pipeline | None = None
        self.metrics: dict[str, Any] = {}

        self._load_intents()

    def _load_intents(self) -> None:
        if not self.intents_path.exists():
            raise FileNotFoundError(
                f"File intents JSON tidak ditemukan di: {self.intents_path}"
            )
        raw = json.loads(self.intents_path.read_text(encoding="utf-8"))
        intents = raw.get("intents", [])
        if not intents:
            raise ValueError("File intents JSON tidak memiliki daftar 'intents'.")

        self._patterns: list[str] = []
        self._tags: list[str] = []
        self._responses = {}

        for entry in intents:
            tag = str(entry["tag"]).strip()
            patterns = [str(p).strip() for p in entry.get("patterns", []) if str(p).strip()]
            responses = [str(r).strip() for r in entry.get("responses", []) if str(r).strip()]
            if not tag or not patterns or not responses:
                raise ValueError(f"Intent '{tag}' memiliki patterns atau responses kosong.")
            self._responses[tag] = responses
            for p in patterns:
                self._patterns.append(p)
                self._tags.append(tag)

    def preprocess(self, text: str) -> str:
        """Case folding, punctuation removal, light stopword filtering, and Sastrawi stemming."""
        lowered = text.lower()
        cleaned = re.sub(r"[^a-z0-9\s]", " ", lowered)
        tokens = [tok for tok in cleaned.split() if tok not in FILLER_STOPWORDS]
        stemmed = []
        for tok in tokens:
            if tok not in self._stem_cache:
                self._stem_cache[tok] = self._stemmer.stem(tok)
            stemmed.append(self._stem_cache[tok])
        return " ".join(stemmed)

    @staticmethod
    def _build_pipeline() -> Pipeline:
        return Pipeline(
            steps=[
                (
                    "tfidf",
                    TfidfVectorizer(
                        ngram_range=(1, 2),
                        sublinear_tf=True,
                        min_df=1,
                    ),
                ),
                ("nb", MultinomialNB(alpha=0.3)),
            ]
        )

    def train_and_evaluate(self, *, n_splits: int = 5, test_size: float = 0.2) -> dict[str, Any]:
        """Evaluate via Stratified K-Fold CV + 80/20 holdout, then train on full intents."""
        processed = [self.preprocess(p) for p in self._patterns]

        skf = StratifiedKFold(
            n_splits=n_splits, shuffle=True, random_state=self.random_state
        )
        cv_preds = cross_val_predict(self._build_pipeline(), processed, self._tags, cv=skf)

        x_train, x_test, y_train, y_test = train_test_split(
            processed,
            self._tags,
            test_size=test_size,
            stratify=self._tags,
            random_state=self.random_state,
        )
        holdout_pipe = self._build_pipeline()
        holdout_pipe.fit(x_train, y_train)
        holdout_preds = holdout_pipe.predict(x_test)

        final_pipe = self._build_pipeline()
        final_pipe.fit(processed, self._tags)
        self._pipeline = final_pipe

        self.metrics = {
            "num_intents": len(self._responses),
            "total_patterns": len(self._patterns),
            "cv_n_splits": n_splits,
            "cv_accuracy": round(float(accuracy_score(self._tags, cv_preds)), 4),
            "cv_macro_f1": round(
                float(f1_score(self._tags, cv_preds, average="macro", zero_division=0)), 4
            ),
            "holdout_accuracy": round(float(accuracy_score(y_test, holdout_preds)), 4),
            "holdout_macro_f1": round(
                float(f1_score(y_test, holdout_preds, average="macro", zero_division=0)),
                4,
            ),
            "classification_report": classification_report(
                self._tags, cv_preds, output_dict=True, zero_division=0
            ),
        }
        return self.metrics

    def respond(self, user_text: str, *, deterministic: bool = False) -> ChatReply:
        """Predict intent and return a structured reply (or fallback if low confidence)."""
        if self._pipeline is None:
            self.train_and_evaluate()

        cleaned_input = user_text.strip()
        if not cleaned_input:
            return ChatReply(
                user_text=user_text,
                preprocessed_text="",
                tag="fallback",
                confidence=0.0,
                response="Silakan ketik pertanyaan Anda terlebih dahulu.",
                is_fallback=True,
            )

        proc = self.preprocess(cleaned_input)
        # Check if input shares at least one vocabulary token with TF-IDF vectorizer
        tfidf_vec = self._pipeline.named_steps["tfidf"].transform([proc])
        if tfidf_vec.nnz == 0:
            return ChatReply(
                user_text=user_text,
                preprocessed_text=proc,
                tag="fallback",
                confidence=0.0,
                response=FALLBACK_RESPONSE,
                is_fallback=True,
            )

        probs = self._pipeline.predict_proba([proc])[0]
        classes = self._pipeline.classes_
        best_idx = int(probs.argmax())
        best_tag = str(classes[best_idx])
        best_conf = round(float(probs[best_idx]), 4)

        if best_conf < self.confidence_threshold:
            return ChatReply(
                user_text=user_text,
                preprocessed_text=proc,
                tag="fallback",
                confidence=best_conf,
                response=FALLBACK_RESPONSE,
                is_fallback=True,
            )

        candidates = self._responses[best_tag]
        chosen = candidates[0] if deterministic else random.choice(candidates)
        return ChatReply(
            user_text=user_text,
            preprocessed_text=proc,
            tag=best_tag,
            confidence=best_conf,
            response=chosen,
            is_fallback=False,
        )


def main() -> None:
    bot = SOPChatbotML()
    metrics = bot.train_and_evaluate()
    print("=== Chatbot ML (TF-IDF + Multinomial Naive Bayes) ===")
    print(
        f"Intents: {metrics['num_intents']} | Patterns: {metrics['total_patterns']} | "
        f"5-Fold CV Acc: {metrics['cv_accuracy']:.4f} | CV Macro-F1: {metrics['cv_macro_f1']:.4f}"
    )
    print("Ketik 'keluar' untuk berhenti.\n")

    while True:
        user_msg = input("Anda : ").strip()
        if user_msg.lower() in {"keluar", "exit", "quit"}:
            print("Bot  : Sampai jumpa!")
            break
        reply = bot.respond(user_msg)
        print(f"Bot  : [{reply.tag} | conf={reply.confidence:.2f}] {reply.response}\n")


if __name__ == "__main__":
    main()
