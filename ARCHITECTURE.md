# SYSTEM ARCHITECTURE — SOP-to-Flowchart Transpiler

**Versi:** 1.0 (Target Architecture — Hasil Phase 1 Audit)  
**Status:** Blueprint Awal (Menunggu Konfirmasi Artefak Eksisting & Persetujuan Sebelum Implementasi)

---

## 1. Tujuan Arsitektur

Arsitektur **SOP-to-Flowchart Transpiler** dirancang untuk memenuhi dua kebutuhan utama secara simultan:

1. **Aplikasi Web Produksi / Portofolio Profesional:** Mengonversi teks SOP Bahasa Indonesia menjadi flowchart Mermaid.js interaktif secara reliabel, dapat diedit, dan diekspor, dengan penanganan error yang ketat.
2. **Platform Implementasi & Evaluasi Akademik NLP:** Memisahkan secara eksplisit tahapan klasifikasi kalimat berbasis model NLP (**IndoBERT** / **TF-IDF+SVM** / **LSTM**) dari tahapan pemodelan logika berbasis LLM (**Ollama Llama 3.1**), sehingga setiap tahap dapat diaudit, dibandingkan metriknya, dan dievaluasi secara ilmiah (*reproducible*).

---

## 2. Prinsip Desain Utama

1. **Pemisahan Tanggung Jawab NLP vs LLM (*Strict NLP/LLM Separation*):**
   - **NLP Engine** bertanggung jawab murni atas segmentasi kalimat, preprocessing Bahasa Indonesia, dan klasifikasi setiap kalimat SOP ke dalam 3 kategori: `Tindakan`, `Kondisi`, atau `Informasi` beserta *confidence score*.
   - **Logical Parser** bertanggung jawab membangun kerangka struktur logika awal (urutan aktivitas, deteksi kata kunci percabangan seperti *jika/apabila/bila/kecuali*, relasi kondisi–cabang, anotasi informasi).
   - **LLM Engine (Ollama Llama 3.1)** menerima hasil klasifikasi NLP + struktur awal dari Logical Parser (bukan hanya teks mentah tanpa konteks NLP) untuk menyempurnakan relasi antarproses, menormalkan label node, memetakan cabang `Ya`/`Tidak` (atau multi-cabang), dan menghasilkan **Intermediate Representation (IR) JSON** yang tervalidasi ketat.
2. **Intermediate Representation (IR) Sebagai Kontrak Tunggal:**
   - Seluruh komunikasi antara Logical Parser / LLM Engine dan Mermaid Generator wajib melewati skema **JSON IR** yang divalidasi oleh Pydantic + Graph Integrity Validator.
3. **Reliabilitas Struktural Flowchart (*Graph Invariants*):**
   - Setiap flowchart yang dihasilkan wajib memenuhi aturan graf: tepat satu `start` node (atau minimal satu entry point yang terhubung), minimal satu `end` node, setiap `process` dan `decision` node dapat dijangkau (*reachable*) dari `start`, setiap `decision` node memiliki minimal 2 cabang kondisi berlabel jelas, dan tidak ada proses yang menggantung tanpa tujuan akhir (*dangling node*).
4. **Preservasi Artefak Riset:**
   - Dataset, notebook eksperimen, dan model terlatih dari riset sebelumnya disimpan terpisah pada direktori `data/`, `research/`, dan `models/` tanpa ditimpa oleh kode aplikasi produksi.

---

## 3. Diagram Arsitektur End-to-End

```mermaid
flowchart TD
    User["Pengguna (Web Browser)"] --> FE["Frontend Web App\n(SOP Editor, Interactive Mermaid Viewer, Export)"]
    FE -->|HTTP JSON / REST| API["FastAPI Application Layer\n(Routers, Request Validation, Error Middleware)"]

    API --> Pre["1. Preprocessing & Sentence Segmenter\n(Segmentasi SOP, Case Folding, Punctuation, Stopwords, Sastrawi)"]
    Pre --> NLP["2. NLP Classification Engine\n(IndoBERT Fine-Tuned | Baseline: SVM / LSTM)"]

    NLP -->|Kalimat + Label + Confidence| Parser["3. Logical Parser\n(Urutan Aktivitas, Deteksi Kondisi & Cabang, Draft IR)"]

    Parser -->|Annotated Sentences + Draft IR| LLM["4. LLM Reasoning Engine\n(Ollama + Llama 3.1, Structured JSON, Retry & Repair)"]
    LLM -->|Fallback jika Ollama Offline / Gagal| Fallback["Deterministic IR Builder\n(Rule-Based Fallback Mode)"]

    LLM --> Validator["5. IR Schema & Graph Validator\n(Pydantic + Reachability + Branch & Terminal Checks)"]
    Fallback --> Validator

    Validator -->|Valid Flowchart IR JSON| MermaidGen["6. Mermaid Generator & Syntax Validator\n(Sanitasi Label, Mapping Shape, Edge Generation)"]
    MermaidGen -->|IR JSON + Mermaid Code + Metadata NLP| API
    API --> FE

    subgraph Research["Artefak Riset & Evaluasi Akademik"]
        Data["data/ (Dataset SOP 3 Label)"]
        Models["models/ (IndoBERT, SVM, LSTM Artifacts)"]
        Notebooks["research/ (Notebooks & Experiment Logs)"]
    end

    Models -.->|Load Read-Only| NLP
```

---

## 4. Alur Pemrosesan Data (Pipeline)

1. **Input Validation Layer:** Memeriksa teks SOP tidak kosong, tidak hanya spasi/simbol, berada dalam batas panjang wajar, dan berbentuk teks valid.
2. **Sentence Segmentation & Preprocessing (`backend/nlp/`):**
   - Memecah dokumen SOP bernomor/berparagraf menjadi unit klausa/kalimat terurut (`raw_text`), mempertahankan teks asli untuk tampilan flowchart dan konteks LLM.
   - Menghasilkan representasi terproses (`cleaned_text`) dengan tahapan: *case folding*, *punctuation removal*, *stopword removal*, dan *stemming* Bahasa Indonesia (**Sastrawi**) — digunakan oleh model klasik (TF-IDF+SVM / LSTM), sementara **IndoBERT** menggunakan tokenizer bawaan (`indobenchmark/indobert-base-p1`) pada teks yang dinormalisasi sesuai pipeline fine-tuning aslinya agar konsisten dengan fase training.
3. **NLP Classification (`backend/nlp/classifiers/`):**
   - Mengklasifikasikan setiap kalimat menjadi salah satu dari 3 label:
     - `Tindakan` -> kandidat **Process Node**
     - `Kondisi` -> kandidat **Decision Node**
     - `Informasi` -> catatan/anotasi, syarat administratif, atau konteks pendukung
   - Mengembalikan `label`, `confidence`, dan `model_used`.
4. **Logical Parser (`backend/parser/`):**
   - Mengelompokkan urutan langkah, mendeteksi struktur percabangan bersyarat (*jika/apabila/bila ... maka ... jika tidak ...*), mengaitkan kalimat `Informasi` ke langkah terdekat, dan menghasilkan *Draft Graph Structure* beserta peringatan struktural awal (mis. kondisi yang tidak eksplisit mencantumkan cabang negatif).
5. **LLM Integration (`backend/llm/`):**
   - Mengirimkan teks SOP, hasil klasifikasi NLP, dan struktur awal dari Logical Parser ke **Ollama (`llama3.1`)** menggunakan *structured JSON output* (`format` JSON schema / strict JSON prompt).
   - Menerapkan **Validation & Retry Loop** (maksimal $N$ percobaan, mis. 2–3 kali): jika JSON tidak valid atau gagal melewati *Graph Validator*, pesan kesalahan validasi dikirim kembali ke LLM sebagai *repair prompt*.
   - Jika Ollama tidak dapat dijangkau atau model tidak tersedia, sistem melaporkan status secara eksplisit dan (secara opsional/terkonfigurasi) menyediakan fallback deterministik berbasis Logical Parser agar sistem tidak crash.
6. **Graph Integrity Validator (`backend/core/validator.py`):**
   - Memverifikasi seluruh invariansi graf sebelum masuk ke Mermaid Generator:
     - Wajib ada node `start` dan `end`.
     - Semua `edge.source` dan `edge.target` merujuk ke `node.id` yang valid.
     - Setiap node `decision` memiliki minimal 2 outgoing edges berlabel (jika hanya 1 cabang pada SOP, validator mendeteksi error atau menerapkan aturan perbaikan eksplisit dengan peringatan).
     - Tidak ada node `process` yang buntu (*dead-end* tanpa jalur menuju `end`).
     - Tidak ada *orphan node* yang terputus dari `start`.
7. **Mermaid Generator (`backend/mermaid/`):**
   - Mengonversi IR JSON valid menjadi sintaks `flowchart TD` (atau `LR` sesuai preferensi pengguna).
   - Mapping bentuk node standar:
     - `start` / `end` -> Stadium / Terminal `([Label])`
     - `process` -> Rectangle `[Label]`
     - `decision` -> Rhombus `{Label}`
     - `info` (opsional / note) -> Parallelogram atau subgraph/anotasi khusus bila ditampilkan
   - Melakukan *escaping* karakter khusus Mermaid (`"`, `[`, `]`, `{`, `}`, `(`, `)`, `;`, newline) untuk mencegah *Mermaid syntax error*.

---

## 5. Kontrak Data: Intermediate Representation (IR) JSON Schema

Setiap output terstruktur sebelum konversi ke Mermaid mengikuti kontrak berikut:

```json
{
  "metadata": {
    "title": "SOP Pengajuan Cuti Karyawan",
    "nlp_model": "indobert-finetuned",
    "llm_model": "llama3.1",
    "mode": "hybrid_nlp_llm",
    "warnings": []
  },
  "sentences": [
    {
      "index": 1,
      "raw_text": "Karyawan mengisi formulir pengajuan cuti.",
      "cleaned_text": "karyawan isi formulir aju cuti",
      "label": "Tindakan",
      "confidence": 0.96
    }
  ],
  "nodes": [
    { "id": "start", "type": "start", "label": "Mulai", "source_sentences": [] },
    { "id": "n1", "type": "process", "label": "Karyawan mengisi formulir cuti", "source_sentences": [1] },
    { "id": "n2", "type": "decision", "label": "Apakah atasan menyetujui?", "source_sentences": [2] },
    { "id": "n3", "type": "process", "label": "HRD mencatat cuti disetujui", "source_sentences": [3] },
    { "id": "n4", "type": "process", "label": "Pengajuan dikembalikan ke karyawan", "source_sentences": [4] },
    { "id": "end", "type": "end", "label": "Selesai", "source_sentences": [] }
  ],
  "edges": [
    { "source": "start", "target": "n1", "label": null },
    { "source": "n1", "target": "n2", "label": null },
    { "source": "n2", "target": "n3", "label": "Ya" },
    { "source": "n2", "target": "n4", "label": "Tidak" },
    { "source": "n3", "target": "end", "label": null },
    { "source": "n4", "target": "end", "label": null }
  ]
}
```

---

## 6. Rancangan Endpoint Backend (FastAPI)

| Method | Endpoint | Deskripsi |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Status kesehatan layanan: status NLP model aktif, koneksi Ollama, dan ketersediaan model `llama3.1`. |
| `POST` | `/api/v1/nlp/classify` | Mengklasifikasikan teks SOP per kalimat menjadi `Tindakan`, `Kondisi`, `Informasi` (berguna untuk inspeksi UI & evaluasi akademik). |
| `POST` | `/api/v1/transpile` | Pipeline lengkap: SOP text -> NLP -> Logical Parser -> LLM (Ollama) -> IR Validator -> Mermaid code. Mendukung parameter `direction` (`TD`/`LR`), `model_choice`, dan `allow_fallback`. |
| `POST` | `/api/v1/mermaid/render-from-ir` | Menghasilkan ulang sintaks Mermaid dari IR JSON yang diedit pengguna di frontend tanpa perlu memanggil ulang LLM. |
| `POST` | `/api/v1/mermaid/validate` | Memvalidasi sintaks Mermaid dan invariansi struktural dari kode/IR yang dimodifikasi pengguna. |

---

## 7. Strategi Error Handling (8 Skenario Wajib)

| Skenario Error | Kode HTTP / Error Code | Mekanisme Penanganan |
| :--- | :--- | :--- |
| **1. SOP Kosong** | `422` (`EMPTY_SOP_INPUT`) | Validasi awal di Pydantic menolak string kosong atau hanya whitespace dengan pesan jelas dalam Bahasa Indonesia. |
| **2. Input Tidak Valid** | `422` (`INVALID_SOP_INPUT`) | Menolak input non-teks, terlalu pendek tanpa kata bermakna, simbol acak, atau melebihi batas karakter maksimum. |
| **3. Koneksi Ollama Terputus** | `503` (`OLLAMA_UNAVAILABLE`) atau `200` dengan `mode: "deterministic_fallback"` | Menangkap `httpx.ConnectError` / `TimeoutException` dengan timeout terukur; melaporkan status error eksplisit atau beralih ke fallback jika diizinkan. |
| **4. Model Tidak Tersedia** | `503` (`MODEL_NOT_FOUND`) | Memeriksa daftar model Ollama (`/api/tags`) dan artefak NLP lokal sebelum inferensi; memberikan pesan panduan spesifik (mis. `ollama pull llama3.1`). |
| **5. JSON Tidak Valid** | Retry internal -> `502` (`INVALID_LLM_JSON`) | Ekstraksi blok JSON + validasi Pydantic; memicu *repair retry* ke LLM hingga batas retry sebelum mengembalikan error terstruktur atau fallback. |
| **6. Mermaid Syntax Error** | `422` / `500` (`MERMAID_SYNTAX_ERROR`) | Sanitasi karakter khusus otomatis di generator + validator aturan sintaks sebelum dikirim ke frontend, ditambah penangkapan error render di sisi klien Mermaid.js. |
| **7. Kondisi Tanpa Cabang** | Auto-repair / `422` (`DECISION_MISSING_BRANCH`) | Graph Validator mendeteksi node `decision` dengan `< 2` outgoing edges; meminta LLM memperbaiki atau melengkapi cabang default secara eksplisit dengan `warning` pada metadata. |
| **8. Proses Tanpa Tujuan Akhir** | Auto-repair / `422` (`DANGLING_PROCESS_NODE`) | Graph Validator memeriksa setiap node non-`end` memiliki jalur menuju `end` (DFS/BFS reverse reachability); menolak atau menyambungkan secara eksplisit ke `end` disertai `warning`. |

---

## 8. Strategi Frontend (Belum Dikunci — Menunggu Konfirmasi)

Karena belum ditemukan implementasi frontend di workspace, framework frontend **belum diasumsikan**. Dua opsi yang disiapkan untuk dipilih pada akhir Phase 1:

- **Opsi A (Direkomendasikan untuk Portofolio Web Profesional): React + TypeScript + Vite + Tailwind CSS + Mermaid.js**
  - Cocok untuk editor SOP split-pane, visualisasi interaktif (*zoom/pan*), panel inspeksi hasil klasifikasi NLP per kalimat, live editing kode Mermaid/IR, serta ekspor SVG/PNG/Markdown.
  - Node.js `v22.20.0` dan npm `10.9.3` sudah tersedia di mesin lokal.
- **Opsi B (Ringan / Monolitik): HTML5 + CSS + Vanilla JS (ES Modules) + Mermaid.js disajikan langsung oleh FastAPI**
  - Lebih sederhana dari sisi build/deployment tanpa tooling frontend terpisah, namun kurang skalabel untuk state editing yang kompleks.

---

## 9. Struktur Direktori Target

Struktur ini memisahkan kode produksi dari artefak riset akademik agar mudah dirawat dan dievaluasi:

```text
SOP-to-Flowchart Transpiler/
├── PROJECT_AUDIT.md
├── ARCHITECTURE.md
├── DEVELOPMENT_ROADMAP.md
├── README.md
├── .env.example
├── .gitignore
├── requirements.txt / pyproject.toml
├── backend/
│   ├── app/
│   │   ├── main.py                  # Entry point FastAPI & middleware
│   │   ├── config.py                # Konfigurasi environment (Ollama URL, model paths)
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── routes_health.py
│   │   │       ├── routes_nlp.py
│   │   │       └── routes_transpile.py
│   │   ├── schemas/
│   │   │   ├── requests.py          # Request models (SOPInput, dll.)
│   │   │   ├── ir.py                # Intermediate Representation JSON Schema
│   │   │   └── responses.py         # Response & Error envelope
│   │   ├── nlp/
│   │   │   ├── segmenter.py         # Pemecah kalimat SOP
│   │   │   ├── preprocessor.py      # Case folding, punctuation, stopword, Sastrawi
│   │   │   ├── base.py              # Interface classifier
│   │   │   ├── indobert_classifier.py
│   │   │   ├── svm_classifier.py
│   │   │   └── lstm_classifier.py
│   │   ├── parser/
│   │   │   └── logical_parser.py    # Ekstraksi urutan, kondisi, dan draft graf
│   │   ├── llm/
│   │   │   ├── ollama_client.py     # Async HTTP client ke Ollama API
│   │   │   ├── prompts.py           # System & repair prompt templates
│   │   │   └── orchestrator.py      # Structured output + retry mechanism
│   │   ├── validation/
│   │   │   └── graph_validator.py   # Validasi invariansi flowchart
│   │   ├── mermaid/
│   │   │   ├── generator.py         # IR JSON -> Mermaid syntax
│   │   │   └── validator.py         # Sanitasi & validasi sintaks Mermaid
│   │   └── services/
│   │       └── transpiler_service.py # Orkestrasi pipeline end-to-end
├── frontend/                        # Dibangun pada Phase 6 (setelah konfirmasi stack)
├── tests/
│   ├── unit/
│   └── integration/
├── data/                            # Dataset SOP berlabel (disalin dari riset eksisting)
├── models/                          # Artefak model terlatih (IndoBERT, SVM, LSTM)
└── research/                        # Notebook eksperimen & laporan evaluasi akademik
```
