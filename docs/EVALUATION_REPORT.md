# Laporan Evaluasi Akademik — SOP-to-Flowchart Transpiler

**Mata Kuliah / Asesmen:** CPMK0503 (UAS) — Implementasi Produk NLP Agent  
**Tanggal Evaluasi:** 21 Desember 2026  
**Sumber Data Empiris:**
- `research/evaluation/nlp_svm_metrics.json` (hasil eksekusi `backend/scripts/train_nlp_models.py --model svm`)
- `research/evaluation/pipeline_benchmark_metrics.json` (hasil eksekusi `backend/scripts/evaluate_pipeline.py`)
- `research/evaluation/mt5_evaluasi_sop.csv` (hasil eksperimen baseline seq2seq `google/mt5-small`)
- Eksekusi suite pengujian otomatis `pytest` (75 unit & integration tests)

---

## 1. Latar Belakang & Justifikasi Arsitektur Hibrida

Pada eksperimen awal (`research/notebooks/SOP_to_Logic_Transpiler.ipynb`), dilakukan fine-tuning model seq2seq `google/mt5-small` secara langsung dari teks SOP Bahasa Indonesia menuju kode Mermaid. Evaluasi terhadap 5 sampel uji (`research/evaluation/mt5_evaluasi_sop.csv`) menunjukkan:
- **Exact Match:** `0/5 (0.0%)`
- **Valid Mermaid Syntax:** `0/5 (0.0%)` (output rusak berupa sentinel token `<extra_id_0>`).

Temuan tersebut mendasari perancangan arsitektur **hibrida modular** pada sistem ini:
1. **NLP Classification Engine** memisahkan peran klasifikasi kalimat SOP (`Tindakan`, `Kondisi`, `Informasi`) secara terukur.
2. **Logical Parser** mengekstrak struktur kontrol prosedural Indonesia ke kontrak **Flowchart Intermediate Representation (IR) JSON**.
3. **Pre-trained LLM (Ollama Llama 3.1)** menyempurnakan IR JSON secara terkontrol dengan *validation & self-repair retry loop* (serta *deterministic fallback*).
4. **Graph Validator & Mermaid Generator** menjamin reliabilitas struktural dan sintaks Mermaid 100% sebelum dirender.

---

## 2. Evaluasi Tahap 1 — Klasifikasi Kalimat SOP (3 Kelas)

**Dataset:** `research/datasets/dataset_sop.csv` — 100 kalimat SOP Bahasa Indonesia dengan distribusi kelas:
- `Tindakan`: 48 kalimat (48%)
- `Kondisi`: 33 kalimat (33%)
- `Informasi`: 19 kalimat (19%)

### 2.1 Studi Ablasi Fitur & Preprocessing (Sastrawi + TF-IDF + Linear SVM)

| Konfigurasi Model | 5-Fold CV Accuracy | 5-Fold CV Macro-F1 | 5-Fold CV Weighted-F1 | Holdout 20% Accuracy | Holdout Macro-F1 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Baseline Sastrawi Default (`word` TF-IDF) | 56.0% | 0.5041 | 0.5535 | 60.0% | 0.5794 |
| SOP-Aware Stopwords (`word` TF-IDF) | 69.0% | 0.6476 | 0.6832 | 70.0% | 0.6956 |
| **SOP-Aware + Word + Char N-gram + BOS (Terpilih)** | **79.0%** | **0.7340** | **0.7776** | **80.0%** | **0.7871** |

**Analisis Kunci:**
- Menghapus stopword standar Sastrawi ternyata menghilangkan penanda logika kritis seperti *"jika"*, *"apabila"*, *"tidak"*, *"belum"*, dan *"kecuali"*. Mempertahankan kata kunci logika (*SOP-aware stopwords*) langsung menaikkan akurasi 5-fold CV sebesar **+13.0 poin** (56% → 69%).
- Penambahan fitur *character n-gram* dan token awal kalimat (`__BOS__`) mengangkat akurasi 5-fold CV menjadi **79.0%** (+23.0 poin dari baseline) dan holdout accuracy menjadi **80.0%**.

### 2.2 Performa Per Kelas (Model Terpilih, 5-Fold Cross-Validation)

| Kelas SOP | Support | Precision | Recall | F1-Score |
| :--- | :---: | :---: | :---: | :---: |
| **Tindakan** | 48 | 0.8298 | 0.8125 | 0.8211 |
| **Kondisi** | 33 | 0.7805 | **0.9697** | **0.8649** |
| **Informasi** | 19 | 0.6667 | 0.4211 | 0.5161 |

*Catatan:* Recall kelas `Kondisi` mencapai **96.97% (32/33)**, yang sangat penting untuk transpiler flowchart karena kesalahan mendeteksi titik percabangan akan merusak logika diagram. Kelas `Informasi` memiliki jumlah sampel paling kecil (19 kalimat), sehingga menjadi kandidat utama penambahan data latih pada pengembangan lanjutan atau fine-tuning IndoBERT (`indobenchmark/indobert-base-p1`).

---

## 3. Evaluasi Tahap 2 — Benchmark End-to-End Pipeline (25 SOP)

**Dataset Benchmark:** `research/datasets/sop_dataset_mermaid.csv` — 25 teks SOP Bahasa Indonesia dengan referensi flowchart Mermaid (mencakup percabangan tunggal, multi-kondisi, cabang paralel, dan 19 SOP dengan siklus/loop).

### 3.1 Hasil Kuantitatif Pipeline Deterministik vs Baseline mT5-small

| Metrik Evaluasi | Baseline `mT5-small` (5 sampel) | SOP-to-Flowchart Transpiler (25 SOP) |
| :--- | :---: | :---: |
| **Validitas Invarian Graf (`FlowchartIRValidator`)** | N/A (tanpa IR) | **25 / 25 (100.0%)** |
| **Validitas Sintaks Mermaid (`MermaidSyntaxValidator`)** | 0 / 5 (0.0%) | **25 / 25 (100.0%)** |
| **Kesepakatan Keberadaan Percabangan (*Decision*)** | 0 / 5 (0.0%) | **25 / 25 (100.0%)** |
| **Recall Deteksi Loop (pada 19 SOP bersiklus)** | 0% | **11 / 19 (57.9%)** |
| **Rata-rata Latensi End-to-End (CPU)** | — | **70.46 ms** (median 67.03 ms, maks. 180.50 ms) |

**Temuan Penting:**
1. Kontrak **FlowchartIR + Graph Validator + Sanitasi Mermaid** berhasil meningkatkan validitas sintaks diagram dari **0.0%** (eksperimen `mT5-small`) menjadi **100.0% (25/25)** tanpa satu pun *orphan node*, *dead-end*, atau *decision* bercabang tunggal.
2. Pada mode deterministik murni, latensi rata-rata hanya **70.46 ms** pada mesin CPU-only.
3. Recall loop pada mode deterministik sebesar **57.9% (11/19)** terjadi karena beberapa SOP menyatakan pengulangan secara implisit (misalnya merujuk kembali ke langkah dua tingkat sebelumnya tanpa frasa *"ulangi/periksa kembali"* yang eksplisit). Inilah celah semantik yang dijembatani oleh **Mode Hybrid LLM (Ollama Llama 3.1)**, sementara mode deterministik bertindak sebagai jaring pengaman (*fallback*) yang menjamin sistem selalu menghasilkan flowchart valid.

---

## 3.2 Evaluasi Generalisasi pada Dataset Sekunder Publik Asli (Hugging Face)

Untuk menguji daya generalisasi agen pada **data nyata yang belum pernah dilihat saat pelatihan (*zero-shot external evaluation*, tanpa modifikasi teks)**, diunduh 3 dataset sekunder publik asli langsung dari Hugging Face via `backend/scripts/fetch_hf_datasets.py` dan dievaluasi dengan `backend/scripts/evaluate_hf_datasets.py` (`research/evaluation/hf_external_benchmark_metrics.json`):

| Dataset Sekunder (Hugging Face — Asli, Tanpa Modifikasi) | Jumlah Data Diuji | Kalimat Diklasifikasikan | Validitas Graf & Mermaid | Rata-rata Latensi |
| :--- | :---: | :---: | :---: | :---: |
| **`ghaniashafiqa/Dataset_Prosedur_Akademik`** (SOP Akademik ID, seluruh split train/val/test) | **178** | 499 (`Tindakan`: 265, `Kondisi`: 109, `Informasi`: 125) | **178 / 178 (100.0%)** | **80.02 ms** (median 27.01 ms) |
| **`ColosseumofRome/wiki_lingua`** (`config=indonesian`, sampel 300 dari 16.308 panduan `id.wikihow.com`, EMNLP 2020) | **300** | 1.566 (`Tindakan`: 1.301, `Kondisi`: 138, `Informasi`: 127) | **300 / 300 (100.0%)** | **147.57 ms** (median 99.69 ms) |
| **`RonnieAllen/mermaid-flowchart-dataset`** (Diagram Mermaid Flowchart eksternal) | **196** | — (Uji `MermaidSyntaxValidator`) | **196 / 196 (100.0%)** | — |

**Total data sekunder eksternal asli yang diuji:** **674 record** (termasuk **478 dokumen prosedural Bahasa Indonesia** / **2.065 kalimat nyata**) dengan tingkat validitas struktural graf & sintaks Mermaid **100.0% (0 error)**. Seluruh metadata sumber dan URL Hugging Face tercatat di `data/external/manifest.json` dan dapat dijelajahi serta diuji langsung pada tab **Dataset HF** di Web UI.

---

## 4. Verifikasi Reliabilitas & 8 Skenario Error Wajib

Seluruh 8 skenario error yang didefinisikan pada `ARCHITECTURE.md` telah diuji otomatis dalam `backend/tests/integration/test_api_transpile.py` dan seluruh suite `pytest` (**75/75 PASSED**):

| # | Skenario Error | Status HTTP & Error Code | Hasil Uji |
| :---: | :--- | :--- | :---: |
| 1 | Teks SOP kosong / whitespace | `422` (`EMPTY_SOP_INPUT`) | Lulus |
| 2 | Input tidak valid (simbol/angka saja, terlalu pendek/panjang) | `422` (`INVALID_SOP_INPUT`) | Lulus |
| 3 | Koneksi Ollama terputus (`allow_fallback=False` vs `True`) | `503` (`OLLAMA_UNAVAILABLE`) / `200` (`deterministic_fallback`) | Lulus |
| 4 | Model Ollama atau artefak IndoBERT tidak tersedia | `503` (`MODEL_NOT_AVAILABLE`) | Lulus |
| 5 | Output LLM bukan JSON valid (setelah 3x retry/repair) | `502` (`INVALID_LLM_JSON`) | Lulus |
| 6 | Kesalahan sintaks pada kode Mermaid hasil edit manual | `200` (`valid: false` + daftar error & nomor baris) | Lulus |
| 7 | Node `decision` tanpa minimal 2 cabang keluar | `422` (`INCOMPLETE_DECISION_BRANCH`) | Lulus |
| 8 | Node `process` buntu tanpa jalur menuju `end` | `422` (`DANGLING_PROCESS_NODE`) | Lulus |
