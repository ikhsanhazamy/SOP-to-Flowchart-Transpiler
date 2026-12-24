"""Structured prompt templates for Ollama Llama 3.1 FlowchartIR generation and repair."""

from __future__ import annotations

import json

from app.schemas.flowchart_ir import FlowDirection, FlowchartIR
from app.schemas.nlp import SentenceClassification

SYSTEM_PROMPT = """Anda adalah AI Software Architect khusus transpiler SOP berbahasa Indonesia ke JSON Intermediate Representation (FlowchartIR).

TUGAS ANDA:
Menerima teks SOP Indonesia, anotasi klasifikasi NLP 3 kelas (Tindakan, Kondisi, Informasi), serta draf awal FlowchartIR dari Logical Parser, lalu menyempurnakan struktur logika, percabangan, loop pengulangan, dan label node berbahasa Indonesia yang ringkas dan jelas.

ATURAN MUTLAK SKEMA JSON:
1. Keluarkan HANYA objek JSON murni yang valid tanpa teks pengantar, tanpa penjelasan, dan tanpa blok markdown (```).
2. Struktur wajib:
{
  "metadata": {
    "title": "<string judul SOP>",
    "direction": "TD" | "LR"
  },
  "nodes": [
    {
      "id": "<alfanumerik_underscore, diawali huruf>",
      "type": "start" | "process" | "decision" | "end",
      "label": "<teks bahasa Indonesia ringkas>",
      "source_sentence_ids": [<int>],
      "nlp_label": "Tindakan" | "Kondisi" | "Informasi" | null
    }
  ],
  "edges": [
    {
      "source": "<node_id>",
      "target": "<node_id>",
      "condition": "<label cabang jika source decision, atau null>"
    }
  ],
  "info_notes": [
    {
      "sentence_id": <int>,
      "text": "<teks informasi>",
      "nlp_label": "Informasi"
    }
  ]
}

ATURAN INVARIAN GRAF (WAJIB DIPENUHI 100%):
- Tepat SATU node bertipe "start" (id: "start", label: "Mulai") tanpa edge masuk dan minimal 1 edge keluar.
- Minimal SATU node bertipe "end" (id: "end", label: "Selesai") dengan minimal 1 edge masuk dan tanpa edge keluar.
- Setiap node bertipe "decision" WAJIB memiliki minimal 2 edge keluar dengan label "condition" yang TIDAK kosong dan BERBEDA (misalnya "Ya" dan "Tidak").
- Setiap node bertipe "process" WAJIB memiliki minimal 1 edge masuk dan minimal 1 edge keluar.
- Tidak boleh ada node yatim (semua node harus bisa dijangkau dari "start").
- Tidak boleh ada proses buntu / dead-end atau loop tanpa jalan keluar (setiap node non-end harus punya jalur menuju "end").
- Tidak boleh ada self-loop (source == target).
- Hormati anotasi NLP: kalimat berlabel "Informasi" simpan di "info_notes", bukan sebagai langkah proses kecuali tidak ada langkah lain.
- Gunakan bahasa Indonesia yang baku, ringkas, dan jelas untuk semua label node."""


def build_structuring_prompt(
    *,
    raw_sop_text: str,
    nlp_sentences: list[SentenceClassification],
    draft_ir: FlowchartIR,
    title: str,
    direction: FlowDirection,
) -> str:
    """Build the user prompt supplying SOP text, NLP annotations, and Logical Parser draft."""
    annotated_lines = [
        {
            "sentence_id": s.sentence_id,
            "text": s.raw_text,
            "nlp_label": s.label,
            "confidence": s.confidence,
        }
        for s in nlp_sentences
    ]

    draft_summary = {
        "nodes": [n.model_dump() for n in draft_ir.nodes],
        "edges": [e.model_dump() for e in draft_ir.edges],
        "info_notes": [note.model_dump() for note in draft_ir.info_notes],
    }

    return (
        f"Judul Flowchart: {title}\n"
        f"Arah Diagram: {direction}\n\n"
        f"=== TEKS SOP ASLI ===\n{raw_sop_text.strip()}\n\n"
        f"=== HASIL KLASIFIKASI NLP (3 KELAS) ===\n"
        f"{json.dumps(annotated_lines, ensure_ascii=False, separators=(',', ':'))}\n\n"
        f"=== DRAF AWAL LOGICAL PARSER (JSON IR) ===\n"
        f"{json.dumps(draft_summary, ensure_ascii=False, separators=(',', ':'))}\n\n"
        "Instruksi: Sempurnakan draf JSON IR di atas agar alur proses, percabangan, "
        "loop pengulangan (jika ada), dan label node benar-benar akurat sesuai konteks SOP. "
        "Keluarkan HANYA satu objek JSON FlowchartIR ringkas (tanpa spasi/baris berlebihan) yang valid."
    )


def build_repair_prompt(error_summary: str) -> str:
    """Build a targeted self-repair prompt when LLM output fails JSON or graph validation."""
    return (
        "Output JSON sebelumnya GAGAL validasi dengan error berikut:\n"
        f"{error_summary}\n\n"
        "PERBAIKI seluruh error di atas dan keluarkan ulang HANYA satu objek JSON FlowchartIR "
        "yang valid 100% sesuai skema dan invarian graf (tepat 1 start, minimal 1 end, setiap "
        "decision memiliki minimal 2 cabang berlabel unik, tidak ada node yatim, dan semua node "
        "memiliki jalur menuju end)."
    )
