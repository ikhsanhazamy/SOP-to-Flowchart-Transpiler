# SOP-to-Flowchart Transpiler (NLP Agent)

Aplikasi web modular berbasis **NLP Engine (Sastrawi + TF-IDF/SVM & IndoBERT-ready) + Logical Parser + Ollama (Llama 3.1) + Graph Validator + Mermaid.js** untuk mengonversi teks *Standard Operating Procedure* (SOP) berbahasa Indonesia menjadi diagram flowchart interaktif yang tervalidasi secara struktural dan sintaktis.

Proyek ini dikembangkan sebagai implementasi produk **NLP Agent** (*Asesmen CPMK0503 / UAS*) yang memisahkan secara eksplisit tahapan klasifikasi NLP dari pemodelan logika LLM melalui kontrak tunggal **Flowchart Intermediate Representation (IR) JSON**.

---

## Fitur Utama

1. **Preprocessing & Klasifikasi NLP Bahasa Indonesia (3 Kelas):**
   - Segmentasi kalimat SOP bernomor/berpoin/paragraf, *case folding*, penghapusan tanda baca, *SOP-aware stopword removal* (mempertahankan kata kunci logika seperti *jika, apabila, tidak, kecuali, ulangi*), dan stemming **Sastrawi**.
   - Klasifikasi otomatis ke 3 kelas: **`Tindakan`**, **`Kondisi`**, dan **`Informasi`** beserta *confidence score*.
   - Mendukung **TF-IDF (Word+Char+BOS) + Linear SVM** terlatih secara lokal (CPU-friendly) serta loader *plug-and-play* untuk **IndoBERT (`indobenchmark/indobert-base-p1`)**.
2. **Logical Parser & Graph Reliability Validator:**
   - Membangun `FlowchartIR` JSON tervalidasi Pydantic dengan ekstraksi kondisi, cabang positif/negatif, loop, terminasi, dan pelestarian catatan `Informasi`.
   - Menegakkan 7 invarian graf: tepat satu `start`, minimal satu `end`, setiap `decision` memiliki $\ge 2$ cabang berlabel unik, bebas *orphan node*, dan bebas *dead-end*.
3. **LLM Reasoning Engine (Ollama Llama 3.1) dengan Retry & Fallback:**
   - Memanfaatkan *pre-trained model* **Llama 3.1** lokal via Ollama untuk menyempurnakan IR JSON dengan mekanisme *validation & self-repair retry loop* (maksimal 3 percobaan).
   - Mendukung **Deterministic Fallback** yang transparan ketika layanan Ollama sedang offline, sehingga aplikasi tetap andal saat demo.
4. **Mermaid.js Generator & Syntax Validator:**
   - Sanitasi otomatis karakter khusus Mermaid (`"`, `;`, `<`, `>`, `#`, newline, pipe `|`) dan validasi sintaks menyeluruh sebelum render.
5. **Antarmuka Web Interaktif (Single-Command Launch):**
   - Disajikan langsung oleh FastAPI di `http://127.0.0.1:8000/`.
   - Dilengkapi 5 contoh preset SOP Bahasa Indonesia, panel **Inspeksi NLP per kalimat**, kanvas flowchart interaktif (*zoom & pan*), **Live Editor Mermaid** & **Live Editor IR JSON**, indikator status sistem, serta ekspor **SVG, PNG, `.mmd`, dan `.ir.json`**.

---

## Arsitektur Pipeline

```text
Teks SOP Indonesia
  │
  ▼  1. Preprocessing & Segmenter (Sastrawi SOP-Aware)
  ▼  2. NLP Classifier (TF-IDF+SVM / IndoBERT) ──► Label: Tindakan | Kondisi | Informasi
  ▼  3. Logical Parser ──────────────────────────► Draft FlowchartIR JSON
  ▼  4. Ollama Llama 3.1 (Opsional + Retry) ─────► Refined FlowchartIR JSON (Fallback jika offline)
  ▼  5. Graph Reliability Validator ─────────────► Verifikasi Start, End, Branch >= 2, Reachability
  ▼  6. Mermaid Generator & Syntax Validator ────► Kode Mermaid.js Valid
  ▼  7. Web UI Interaktif (Mermaid.js v10) ──────► Render SVG, Live Edit, Ekspor SVG/PNG/MMD/JSON
```

---

## Ringkasan Evaluasi Empiris

Seluruh metrik berikut berasal dari eksekusi aktual pada dataset lokal (rincian lengkap di [docs/EVALUATION_REPORT.md](docs/EVALUATION_REPORT.md)):

| Pengujian | Metrik Utama | Hasil Aktual |
| :--- | :--- | :--- |
| **Klasifikasi NLP 3 Kelas** (`dataset_sop.csv`, 100 kalimat) | 5-Fold CV Accuracy / Holdout 20% Accuracy | **79.0%** / **80.0%** (naik +23 poin dari baseline 56.0%) |
| **Deteksi Kelas `Kondisi`** (`dataset_sop.csv`) | 5-Fold CV Recall / F1-Score | **97.0%** / **86.5%** |
| **Benchmark End-to-End 25 SOP** (`sop_dataset_mermaid.csv`) | Validitas Graf & Sintaks Mermaid | **25/25 (100.0%)** vs baseline `mT5-small` **0/5 (0.0%)** |
| **Generalisasi HF: Prosedur Akademik ID** (`ghaniashafiqa/Dataset_Prosedur_Akademik`, 178 SOP asli) | Validitas Graf & Mermaid / Latensi | **178/178 (100.0%)** / **80.02 ms** (499 kalimat) |
| **Generalisasi HF: WikiLingua Indonesia** (`ColosseumofRome/wiki_lingua`, 300/16.308 panduan asli) | Validitas Graf & Mermaid / Latensi | **300/300 (100.0%)** / **147.57 ms** (1.566 kalimat) |
| **Validasi HF: Mermaid Flowchart Corpus** (`RonnieAllen/mermaid-flowchart-dataset`, 196 diagram asli) | Penerimaan `MermaidSyntaxValidator` | **196/196 (100.0%)** |
| **Deteksi Percabangan & Latensi** (25 SOP) | Agreement Percabangan / Rata-rata Latensi | **25/25 (100.0%)** / **70.46 ms** per SOP |
| **Automated Test Suite** (`pytest`) | Unit + Integration + 8 Skenario Error Wajib | **77/77 PASSED (100%)** |

---

## Cara Instalasi & Menjalankan Aplikasi

### 1. Prasyarat
- Python 3.12 (`.venv` proyek sudah dikonfigurasi)
- *(Opsional untuk Mode Hybrid LLM)* [Ollama](https://ollama.com/) dengan model `llama3.1` (`ollama pull llama3.1`)

### 2. Jalankan Aplikasi Web + API (1 Perintah)

```powershell
# Jalankan server FastAPI (otomatis menyajikan Web UI di http://127.0.0.1:8000/)
.\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

Setelah server berjalan, buka browser ke:
- **Web UI Interaktif:** `http://127.0.0.1:8000/`
- **Dokumentasi OpenAPI / Swagger:** `http://127.0.0.1:8000/docs`

### 3. (Opsional) Mengaktifkan Ollama Llama 3.1 untuk Mode Hybrid LLM

```powershell
# Di terminal terpisah (jika daemon Ollama belum berjalan)
ollama serve
```

Jika Ollama tidak dijalankan, aplikasi tetap berjalan penuh menggunakan **Mode Deterministik** atau **Hybrid (Auto-Fallback)** dengan indikator status yang transparan di pojok kanan atas UI.

### 4. Menjalankan Pengujian & Evaluasi Reproducible

```powershell
# Jalankan seluruh unit & integration test (75 tests)
.\.venv\Scripts\pytest.exe -v

# Latih & evaluasi ulang model NLP (TF-IDF + Linear SVM)
.\.venv\Scripts\python.exe backend\scripts\train_nlp_models.py --model svm

# Jalankan benchmark end-to-end pada 25 SOP gold standard
.\.venv\Scripts\python.exe backend\scripts\evaluate_pipeline.py
```

---

## Daftar Endpoint REST API

| Method | Endpoint | Deskripsi |
| :--- | :--- | :--- |
| `GET` | `/` | Antarmuka Web UI interaktif SOP-to-Flowchart Transpiler |
| `GET` | `/api/v1/health` | Status kesehatan sistem (NLP model & koneksi Ollama Llama 3.1) |
| `GET` | `/api/v1/examples` | Daftar 5 preset SOP Bahasa Indonesia untuk demo |
| `POST` | `/api/v1/classify` | Preprocessing Sastrawi + klasifikasi NLP 3 kelas per kalimat |
| `POST` | `/api/v1/parse` | NLP + Logical Parser → Draft `FlowchartIR` JSON + validasi graf |
| `POST` | `/api/v1/structure` | NLP + Logical Parser + Ollama Llama 3.1 → Validated `FlowchartIR` JSON |
| `POST` | `/api/v1/transpile` | Pipeline penuh end-to-end → IR JSON + kode Mermaid tervalidasi |
| `POST` | `/api/v1/mermaid/render-from-ir` | Validasi ulang `FlowchartIR` hasil edit & render Mermaid tanpa LLM |
| `POST` | `/api/v1/mermaid/validate` | Validasi sintaks kode Mermaid yang diedit manual |

---

## Dokumentasi Terkait

- [ARCHITECTURE.md](ARCHITECTURE.md) — Blueprint arsitektur sistem & strategi 8 skenario error
- [PROJECT_AUDIT.md](PROJECT_AUDIT.md) — Audit codebase awal & konsolidasi aset riset
- [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) — Log progres bertahap Phase 1–8
- [docs/EVALUATION_REPORT.md](docs/EVALUATION_REPORT.md) — Laporan evaluasi kuantitatif akademik
- [docs/PRESENTASI_UAS_CPMK0503.md](docs/PRESENTASI_UAS_CPMK0503.md) — Panduan & *script* presentasi UAS ≤ 10 menit
