"""Dataset inventory, provenance, and sample browser endpoints (Hugging Face + local benchmarks)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Query, Request

router = APIRouter(prefix="/api/v1", tags=["Datasets & Provenance"])


def _read_json_if_exists(path: Path) -> Any | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


@router.get("/datasets")
def get_datasets_overview(request: Request) -> dict[str, Any]:
    """Return provenance metadata and empirical evaluation metrics for all datasets."""
    settings = request.app.state.settings
    external_dir = settings.resolve_path("data/external")
    eval_dir = settings.resolve_path("research/evaluation")
    local_ds_dir = settings.resolve_path("research/datasets")

    manifest = _read_json_if_exists(external_dir / "manifest.json") or {"datasets": []}
    hf_eval = _read_json_if_exists(eval_dir / "hf_external_benchmark_metrics.json")
    svm_metrics = _read_json_if_exists(eval_dir / "nlp_svm_metrics.json")
    local_bench = _read_json_if_exists(eval_dir / "pipeline_benchmark_metrics.json")

    local_datasets = []
    sop_csv = local_ds_dir / "dataset_sop.csv"
    if sop_csv.exists():
        with sop_csv.open("r", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        selected = (svm_metrics or {}).get("ablation", {}).get("sop_aware_word_char_bos", {})
        local_datasets.append(
            {
                "id": "local/dataset_sop.csv",
                "title": "Dataset Klasifikasi Kalimat SOP (Supervised 3 Kelas)",
                "type": "Data Latih & Uji Model NLP (Tindakan / Kondisi / Informasi)",
                "language": "Indonesian (id)",
                "records": len(rows),
                "metrics": {
                    "cv_accuracy": selected.get("cross_validation", {}).get("accuracy"),
                    "holdout_accuracy": selected.get("holdout_split", {}).get("accuracy"),
                    "kondisi_recall": (
                        selected.get("cross_validation", {})
                        .get("per_class", {})
                        .get("Kondisi", {})
                        .get("recall")
                    ),
                },
            }
        )

    mermaid_csv = local_ds_dir / "sop_dataset_mermaid.csv"
    if mermaid_csv.exists():
        with mermaid_csv.open("r", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        local_datasets.append(
            {
                "id": "local/sop_dataset_mermaid.csv",
                "title": "Gold Benchmark SOP Indonesia -> Mermaid",
                "type": "Data Uji End-to-End Transpiler",
                "language": "Indonesian (id)",
                "records": len(rows),
                "metrics": {
                    "graph_validity_rate": (local_bench or {}).get("graph_validity_rate"),
                    "mermaid_syntax_validity_rate": (local_bench or {}).get(
                        "mermaid_syntax_validity_rate"
                    ),
                    "mean_latency_ms": (local_bench or {}).get("latency_ms", {}).get("total_mean"),
                },
            }
        )

    return {
        "policy": manifest.get(
            "policy",
            "Dataset sekunder publik diunduh langsung dari Hugging Face tanpa modifikasi teks.",
        ),
        "fetched_at_utc": manifest.get("fetched_at_utc"),
        "external_huggingface_datasets": manifest.get("datasets", []),
        "hf_external_evaluation": hf_eval,
        "local_supervised_datasets": local_datasets,
    }


@router.get("/datasets/samples")
def browse_dataset_samples(
    request: Request,
    source: Literal["prosedur_akademik", "wikilingua_id", "sop_mermaid"] = Query(
        default="prosedur_akademik"
    ),
    q: str = Query(default="", description="Kata kunci pencarian opsional."),
    limit: int = Query(default=15, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Browse genuine unmodified records from Hugging Face or local benchmark datasets."""
    settings = request.app.state.settings
    external_dir = settings.resolve_path("data/external")
    local_ds_dir = settings.resolve_path("research/datasets")
    query_lower = q.strip().lower()

    items: list[dict[str, Any]] = []
    source_meta: dict[str, str] = {}

    if source == "prosedur_akademik":
        source_meta = {
            "name": "ghaniashafiqa/Dataset_Prosedur_Akademik",
            "url": "https://huggingface.co/datasets/ghaniashafiqa/Dataset_Prosedur_Akademik",
            "origin": "Hugging Face (Secondary Public Dataset — Unmodified)",
        }
        raw = _read_json_if_exists(external_dir / "hf_prosedur_akademik_id.json") or []
        for idx, row in enumerate(raw, start=1):
            title = str(row.get("Question", "")).strip()
            text = str(row.get("Answer", "")).strip()
            if query_lower and query_lower not in f"{title} {text}".lower():
                continue
            items.append(
                {
                    "id": f"hf-prosedur-{idx}",
                    "split": row.get("_hf_split", "train"),
                    "title": title,
                    "text": text,
                    "source_url": source_meta["url"],
                }
            )

    elif source == "wikilingua_id":
        source_meta = {
            "name": "ColosseumofRome/wiki_lingua (indonesian)",
            "url": "https://huggingface.co/datasets/ColosseumofRome/wiki_lingua",
            "origin": "Hugging Face / id.wikihow.com (EMNLP 2020 — Unmodified)",
        }
        raw = _read_json_if_exists(external_dir / "hf_wikilingua_id_300.json") or []
        for idx, row in enumerate(raw, start=1):
            article = row.get("article", {})
            sections = article.get("section_name") or []
            summaries = article.get("summary") or []
            url = str(row.get("url", source_meta["url"]))
            title = (
                sections[0]
                if sections
                else url.rsplit("/", 1)[-1].replace("-", " ")
            )
            text = str(summaries[0]).strip() if summaries else ""
            if len(text) < 15:
                continue
            if query_lower and query_lower not in f"{title} {text}".lower():
                continue
            items.append(
                {
                    "id": f"hf-wikilingua-{idx}",
                    "split": "train",
                    "title": str(title).strip(),
                    "text": text,
                    "source_url": url,
                }
            )

    else:
        source_meta = {
            "name": "sop_dataset_mermaid.csv (Gold Benchmark)",
            "url": "",
            "origin": "Local Gold Benchmark SOP -> Mermaid",
        }
        csv_path = local_ds_dir / "sop_dataset_mermaid.csv"
        if csv_path.exists():
            with csv_path.open("r", encoding="utf-8-sig") as f:
                for idx, row in enumerate(csv.DictReader(f), start=1):
                    text = str(row.get("input", "")).strip()
                    title = f"Benchmark SOP #{idx}"
                    if query_lower and query_lower not in text.lower():
                        continue
                    items.append(
                        {
                            "id": f"local-bench-{idx}",
                            "split": "benchmark",
                            "title": title,
                            "text": text,
                            "source_url": "",
                        }
                    )

    total = len(items)
    sliced = items[offset : offset + limit]
    return {
        "source": source,
        "meta": source_meta,
        "total": total,
        "offset": offset,
        "limit": limit,
        "items": sliced,
    }
