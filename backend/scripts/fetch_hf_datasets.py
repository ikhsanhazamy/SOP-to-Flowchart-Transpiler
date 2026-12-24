"""Download genuine, unmodified secondary datasets directly from Hugging Face.

Datasets fetched (original text preserved verbatim, zero synthetic modification):
1. ghaniashafiqa/Dataset_Prosedur_Akademik (all 178 Indonesian academic procedure records)
2. ColosseumofRome/wiki_lingua [config=indonesian] (300 genuine Indonesian WikiHow procedural guides)
3. RonnieAllen/mermaid-flowchart-dataset (genuine text-to-Mermaid flowchart JSONL corpus)

Usage:
    python backend/scripts/fetch_hf_datasets.py
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXTERNAL_DIR = PROJECT_ROOT / "data" / "external"
HF_ROWS_API = "https://datasets-server.huggingface.co/rows"


def fetch_hf_rows(
    client: httpx.Client,
    *,
    dataset: str,
    config: str,
    split: str,
    max_rows: int | None = None,
    page_size: int = 100,
) -> tuple[list[dict[str, Any]], int]:
    """Fetch paginated rows verbatim from the official Hugging Face Datasets Server API."""
    records: list[dict[str, Any]] = []
    offset = 0
    total_available = 0

    while True:
        length = page_size
        if max_rows is not None:
            remaining = max_rows - len(records)
            if remaining <= 0:
                break
            length = min(page_size, remaining)

        resp = client.get(
            HF_ROWS_API,
            params={
                "dataset": dataset,
                "config": config,
                "split": split,
                "offset": offset,
                "length": length,
            },
        )
        resp.raise_for_status()
        payload = resp.json()
        total_available = int(payload.get("num_rows_total", 0))
        batch = payload.get("rows", [])
        if not batch:
            break

        for item in batch:
            row = dict(item.get("row", {}))
            row["_hf_row_idx"] = item.get("row_idx")
            row["_hf_split"] = split
            records.append(row)

        offset += len(batch)
        if offset >= total_available:
            break

    return records, total_available


def main() -> None:
    EXTERNAL_DIR.mkdir(parents=True, exist_ok=True)
    fetched_at = datetime.now(timezone.utc).isoformat()

    with httpx.Client(timeout=30.0, follow_redirects=True) as client:
        # 1. ghaniashafiqa/Dataset_Prosedur_Akademik (ALL splits: train + validation + test)
        print("[1/3] Mengunduh ghaniashafiqa/Dataset_Prosedur_Akademik (seluruh split)...")
        prosedur_rows: list[dict[str, Any]] = []
        split_counts: dict[str, int] = {}
        for split in ("train", "validation", "test"):
            rows, total = fetch_hf_rows(
                client,
                dataset="ghaniashafiqa/Dataset_Prosedur_Akademik",
                config="default",
                split=split,
            )
            prosedur_rows.extend(rows)
            split_counts[split] = total

        prosedur_json_path = EXTERNAL_DIR / "hf_prosedur_akademik_id.json"
        prosedur_csv_path = EXTERNAL_DIR / "hf_prosedur_akademik_id.csv"
        prosedur_json_path.write_text(
            json.dumps(prosedur_rows, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        with prosedur_csv_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f, fieldnames=["_hf_split", "_hf_row_idx", "Question", "Answer"]
            )
            writer.writeheader()
            for r in prosedur_rows:
                writer.writerow(
                    {
                        "_hf_split": r.get("_hf_split"),
                        "_hf_row_idx": r.get("_hf_row_idx"),
                        "Question": r.get("Question", ""),
                        "Answer": r.get("Answer", ""),
                    }
                )
        print(f"    -> Tersimpan {len(prosedur_rows)} baris ({split_counts}) ke {prosedur_csv_path.name}")

        # 2. ColosseumofRome/wiki_lingua [indonesian] (300 authentic Indonesian WikiHow procedural guides)
        print("[2/3] Mengunduh ColosseumofRome/wiki_lingua (config=indonesian, 300 sampel asli)...")
        wikilingua_rows, wikilingua_total = fetch_hf_rows(
            client,
            dataset="ColosseumofRome/wiki_lingua",
            config="indonesian",
            split="train",
            max_rows=300,
            page_size=50,
        )
        wikilingua_json_path = EXTERNAL_DIR / "hf_wikilingua_id_300.json"
        wikilingua_json_path.write_text(
            json.dumps(wikilingua_rows, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(
            f"    -> Tersimpan {len(wikilingua_rows)} artikel dari total {wikilingua_total:,} "
            f"korpus WikiLingua Indonesia ke {wikilingua_json_path.name}"
        )

        # 3. RonnieAllen/mermaid-flowchart-dataset (full.jsonl verbatim from HF Hub)
        print("[3/3] Mengunduh RonnieAllen/mermaid-flowchart-dataset (data/full.jsonl)...")
        mermaid_url = (
            "https://huggingface.co/datasets/RonnieAllen/mermaid-flowchart-dataset"
            "/resolve/main/data/full.jsonl"
        )
        m_resp = client.get(mermaid_url)
        m_resp.raise_for_status()
        mermaid_path = EXTERNAL_DIR / "hf_mermaid_flowchart_dataset.jsonl"
        mermaid_path.write_bytes(m_resp.content)
        mermaid_line_count = sum(
            1 for line in mermaid_path.read_text(encoding="utf-8").splitlines() if line.strip()
        )
        print(f"    -> Tersimpan {mermaid_line_count} baris Mermaid flowchart asli ke {mermaid_path.name}")

    # Save provenance manifest
    manifest = {
        "fetched_at_utc": fetched_at,
        "policy": "Genuine public secondary datasets downloaded verbatim from Hugging Face (no synthetic modification).",
        "datasets": [
            {
                "id": "ghaniashafiqa/Dataset_Prosedur_Akademik",
                "url": "https://huggingface.co/datasets/ghaniashafiqa/Dataset_Prosedur_Akademik",
                "language": "Indonesian (id)",
                "type": "Secondary Public Dataset — Indonesian Academic Procedures / SOP",
                "local_files": [
                    "data/external/hf_prosedur_akademik_id.csv",
                    "data/external/hf_prosedur_akademik_id.json",
                ],
                "records_downloaded": len(prosedur_rows),
                "total_records_on_hub": sum(split_counts.values()),
                "splits": split_counts,
            },
            {
                "id": "ColosseumofRome/wiki_lingua",
                "config": "indonesian",
                "url": "https://huggingface.co/datasets/ColosseumofRome/wiki_lingua",
                "language": "Indonesian (id)",
                "type": "Secondary Public Dataset — WikiHow Indonesian Procedural Guides (Ladhak et al., EMNLP 2020)",
                "local_files": ["data/external/hf_wikilingua_id_300.json"],
                "records_downloaded": len(wikilingua_rows),
                "total_records_on_hub": wikilingua_total,
            },
            {
                "id": "RonnieAllen/mermaid-flowchart-dataset",
                "url": "https://huggingface.co/datasets/RonnieAllen/mermaid-flowchart-dataset",
                "language": "English (en) / Mermaid.js",
                "type": "Secondary Public Dataset — Natural Language to Mermaid Flowchart Pairs",
                "local_files": ["data/external/hf_mermaid_flowchart_dataset.jsonl"],
                "records_downloaded": mermaid_line_count,
                "total_records_on_hub": mermaid_line_count,
            },
        ],
    }
    manifest_path = EXTERNAL_DIR / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"\nSelesai! Manifest provenance tersimpan di {manifest_path}")


if __name__ == "__main__":
    main()
