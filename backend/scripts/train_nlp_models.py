"""Train and evaluate Indonesian SOP 3-class NLP models (TF-IDF+SVM & IndoBERT).

Usage:
    python backend/scripts/train_nlp_models.py --model svm
    python backend/scripts/train_nlp_models.py --model indobert --epochs 8
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running script directly from repository root
REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.nlp.svm import TFIDFSVMClassifier
from app.schemas.nlp import VALID_SOP_LABELS


def train_and_evaluate_svm(dataset_path: Path, output_model_path: Path, eval_dir: Path) -> None:
    """Train TF-IDF+SVM with 3-stage ablation on stopwords and Word+Char+BOS features."""
    print(f"[SVM] Dataset: {dataset_path}")

    variants = {
        "default_sastrawi_word": TFIDFSVMClassifier(
            preserve_logic_words=False,
            use_char_ngrams=False,
            add_bos_token=False,
        ),
        "sop_aware_word": TFIDFSVMClassifier(
            preserve_logic_words=True,
            use_char_ngrams=False,
            add_bos_token=False,
        ),
        "sop_aware_word_char_bos": TFIDFSVMClassifier(
            preserve_logic_words=True,
            use_char_ngrams=True,
            add_bos_token=True,
        ),
    }

    ablation_metrics: dict[str, dict] = {}
    for name, clf in variants.items():
        ablation_metrics[name] = clf.train_and_evaluate(dataset_path)

    selected_variant = max(
        ablation_metrics,
        key=lambda k: ablation_metrics[k]["cross_validation"]["macro_f1"],
    )
    selected_clf = variants[selected_variant]
    selected_clf.save(output_model_path)

    eval_dir.mkdir(parents=True, exist_ok=True)
    report_path = eval_dir / "nlp_svm_metrics.json"
    report = {
        "selected_variant": selected_variant,
        "saved_model_path": str(output_model_path),
        "ablation": ablation_metrics,
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n=== HASIL EVALUASI TF-IDF + LINEAR SVM (5-Fold Stratified CV) ===")
    for idx, (name, m) in enumerate(ablation_metrics.items(), start=1):
        cv = m["cross_validation"]
        ho = m["holdout_split"]
        print(
            f"{idx}. {name:<25} | "
            f"CV Acc={cv['accuracy']:.4f}, Macro-F1={cv['macro_f1']:.4f}, Weighted-F1={cv['weighted_f1']:.4f} | "
            f"Holdout Acc={ho['accuracy']:.4f}, Macro-F1={ho['macro_f1']:.4f}"
        )
    print(f"\nModel terpilih ({selected_variant}) disimpan ke: {output_model_path}")
    print(f"Laporan evaluasi disimpan ke: {report_path}")


def train_and_evaluate_indobert(
    dataset_path: Path,
    base_model: str,
    output_dir: Path,
    eval_dir: Path,
    *,
    epochs: int = 8,
    batch_size: int = 8,
    learning_rate: float = 2e-5,
) -> None:
    """Fine-tune indobenchmark/indobert-base-p1 on dataset_sop.csv."""
    try:
        import numpy as np
        import torch
        from sklearn.metrics import accuracy_score, classification_report, f1_score
        from sklearn.model_selection import train_test_split
        from torch.utils.data import Dataset
        from transformers import (
            AutoModelForSequenceClassification,
            AutoTokenizer,
            Trainer,
            TrainingArguments,
        )
    except ImportError as exc:
        print(
            "[ERROR] PyTorch/Transformers belum terpasang. "
            "Jalankan: pip install -r requirements-indobert.txt"
        )
        raise SystemExit(1) from exc

    df = TFIDFSVMClassifier.load_dataset(dataset_path)
    label2id = {lbl: idx for idx, lbl in enumerate(VALID_SOP_LABELS)}
    id2label = {idx: lbl for lbl, idx in label2id.items()}

    train_df, val_df = train_test_split(
        df, test_size=0.2, stratify=df["Label"], random_state=42
    )

    tokenizer = AutoTokenizer.from_pretrained(base_model)

    class SOPTorchDataset(Dataset):
        def __init__(self, texts: list[str], labels: list[int]) -> None:
            self.encodings = tokenizer(
                texts, truncation=True, padding=True, max_length=128
            )
            self.labels = labels

        def __len__(self) -> int:
            return len(self.labels)

        def __getitem__(self, idx: int) -> dict[str, torch.Tensor]:
            item = {k: torch.tensor(v[idx]) for k, v in self.encodings.items()}
            item["labels"] = torch.tensor(self.labels[idx], dtype=torch.long)
            return item

    train_ds = SOPTorchDataset(
        train_df["Teks"].tolist(), [label2id[y] for y in train_df["Label"]]
    )
    val_ds = SOPTorchDataset(
        val_df["Teks"].tolist(), [label2id[y] for y in val_df["Label"]]
    )

    model = AutoModelForSequenceClassification.from_pretrained(
        base_model,
        num_labels=len(VALID_SOP_LABELS),
        id2label=id2label,
        label2id=label2id,
    )

    def compute_metrics(eval_pred):
        logits, labels = eval_pred
        preds = np.argmax(logits, axis=-1)
        return {
            "accuracy": accuracy_score(labels, preds),
            "macro_f1": f1_score(labels, preds, average="macro", zero_division=0),
            "weighted_f1": f1_score(labels, preds, average="weighted", zero_division=0),
        }

    output_dir.mkdir(parents=True, exist_ok=True)
    args = TrainingArguments(
        output_dir=str(output_dir / "checkpoints"),
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        learning_rate=learning_rate,
        weight_decay=0.01,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        metric_for_best_model="macro_f1",
        greater_is_better=True,
        save_total_limit=1,
        report_to="none",
        seed=42,
    )

    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=train_ds,
        eval_dataset=val_ds,
        compute_metrics=compute_metrics,
    )
    trainer.train()

    val_outputs = trainer.predict(val_ds)
    val_preds = np.argmax(val_outputs.predictions, axis=-1)
    y_true = [id2label[y] for y in val_outputs.label_ids]
    y_pred = [id2label[p] for p in val_preds]

    model.save_pretrained(str(output_dir))
    tokenizer.save_pretrained(str(output_dir))

    eval_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = eval_dir / "nlp_indobert_metrics.json"
    metrics_payload = {
        "base_model": base_model,
        "saved_model_dir": str(output_dir),
        "train_samples": len(train_df),
        "val_samples": len(val_df),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4),
        "classification_report": classification_report(
            y_true, y_pred, labels=list(VALID_SOP_LABELS), output_dict=True, zero_division=0
        ),
    }
    metrics_path.write_text(
        json.dumps(metrics_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[IndoBERT] Model disimpan ke: {output_dir}")
    print(f"[IndoBERT] Metrik disimpan ke: {metrics_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Train & evaluate SOP NLP models.")
    parser.add_argument(
        "--model",
        choices=["svm", "indobert"],
        default="svm",
        help="Model yang akan dilatih dan dievaluasi.",
    )
    parser.add_argument("--epochs", type=int, default=8, help="Epoch untuk IndoBERT.")
    args = parser.parse_args()

    settings = get_settings()
    dataset_path = settings.resolve_path(settings.nlp_dataset_path)
    eval_dir = settings.resolve_path("research/evaluation")

    if args.model == "svm":
        train_and_evaluate_svm(
            dataset_path=dataset_path,
            output_model_path=settings.resolve_path(settings.svm_model_path),
            eval_dir=eval_dir,
        )
    else:
        train_and_evaluate_indobert(
            dataset_path=dataset_path,
            base_model=settings.indobert_base_model,
            output_dir=settings.resolve_path(settings.indobert_model_path),
            eval_dir=eval_dir,
            epochs=args.epochs,
        )


if __name__ == "__main__":
    main()
