# PROJECT AUDIT — SOP-to-Flowchart Transpiler

**Tanggal Audit:** 2 Desember 2026 (Revisi 1.1 — Pasca Penemuan & Konsolidasi Aset Lokal)  
**Workspace Proyek:** `D:\Coding\SOP-to-Flowchart Transpiler`  
**Fase:** Phase 1 — Codebase Audit (Diperbarui setelah penemuan file sumber lokal)

---

## 1. Ringkasan Eksekutif

Pada pemeriksaan awal, direktori workspace `D:\Coding\SOP-to-Flowchart Transpiler` masih kosong (0 file). Setelah dilakukan pencarian pada penyimpanan lokal atas izin pengguna, ditemukan sejumlah aset riset dan prototipe terdahulu di `C:\Users\LENOVO\transpiler-ai` dan `D:\Downloads`, serta lingkungan Python (`Anaconda3`) dan model Ollama (`llama3.1:latest`) yang sudah terpasang.

Seluruh aset relevan telah **disalin (tanpa mengubah atau menghapus file asli)** ke dalam folder `research/` pada workspace baru ini agar proyek dapat dibangun secara modular dari awal dengan tetap menjaga hasil riset eksisting (*Preserve Existing Work*).

---

## 2. Inventaris Aset yang Ditemukan & Dikonsolidasi

### 2.1 Prototipe Aplikasi Terdahulu (`research/legacy_prototype/`)

Sumber asli: `C:\Users\LENOVO\transpiler-ai\`

| File | Ukuran | Kondisi & Temuan Audit |
| :--- | :---: | :--- |
| `main.py` | 1.490 B | FastAPI + CORS (`allow_origins=["*"]`), 1 endpoint `POST /api/transpile`, memanggil `ollama.chat(model="llama3.1")` secara langsung untuk menghasilkan sintaks Mermaid mentah. **Kelemahan:** Tidak ada preprocessing/klasifikasi NLP, tidak ada JSON Intermediate Representation (IR), tidak ada validator graf/Mermaid, tidak ada retry, tidak ada error handling (SOP kosong, Ollama mati, model hilang). |
| `index.html` | 4.814 B | Frontend **Vanilla HTML/CSS/JavaScript (ES Module)** memuat **Mermaid.js v10** via CDN (`jsdelivr`). Menampilkan textarea input SOP dan panel render SVG hasil `POST http://127.0.0.1:8000/api/transpile`. **Kelemahan:** Belum ada inspeksi klasifikasi NLP, belum ada editing interaktif, belum ada ekspor SVG/PNG/MMD/JSON, belum ada contoh SOP preset. |

### 2.2 Dataset & Aset Riset (`research/datasets/`, `research/notebooks/`, `research/evaluation/`)

Sumber asli: `D:\Downloads\`

| File di Workspace | Sumber Asli | Deskripsi & Statistik Terverifikasi |
| :--- | :--- | :--- |
| `research/datasets/dataset_sop.csv` | `D:\Downloads\dataset_sop.csv` | **100 kalimat SOP berbahasa Indonesia** dengan kolom `"Teks","Label"` dan 3 kelas: **`Tindakan` (48)**, **`Kondisi` (33)**, **`Informasi` (19)**. Siap digunakan untuk pelatihan, validasi silang, dan evaluasi model klasifikasi NLP (Phase 2). |
| `research/datasets/sop_dataset_mermaid.csv` | `D:\Downloads\sop_dataset.csv` | **25 pasangan teks SOP Indonesia -> kode Mermaid referensi** (`input`, `output`) dengan struktur `flowchart TD`, `A([Mulai])`, percabangan `{...?}`, loop, dan `([Selesai])`. Sangat bernilai sebagai *gold benchmark* evaluasi end-to-end transpiler (Phase 7). |
| `research/notebooks/SOP_to_Logic_Transpiler.ipynb` | `D:\Downloads\SOP_to_Logic_Transpiler.ipynb` | Notebook Google Colab eksperimen fine-tuning `google/mt5-small` langsung dari teks SOP ke Mermaid. |
| `research/evaluation/mt5_evaluasi_sop.csv` | `D:\Downloads\evaluasi_sop.csv` | Bukti evaluasi 5 sampel uji mT5-small: seluruh prediksi menghasilkan token rusak `<extra_id_0>` dengan `exact_match = False` dan `valid_mermaid = False`. Memperkuat justifikasi ilmiah arsitektur hibrida (NLP + Logical Parser + LLM + JSON IR + Validator). |
| `research/evaluation/mt5_hasil_flowchart.mmd` | `D:\Downloads\hasil_flowchart.mmd` | Sampel output Mermaid mentah gagal dari eksperimen mT5-small. |

### 2.3 Aset yang Belum Ditemukan di Disk Lokal

| Aset | Status | Dampak & Rencana Penanganan |
| :--- | :--- | :--- |
| **Bobot model IndoBERT fine-tuned** (`indobenchmark/indobert-base-p1`) | Tidak ditemukan di disk lokal maupun cache HuggingFace (`~/.cache/huggingface/hub` kosong). | Kemungkinan tersimpan di Google Colab/Drive. Arsitektur Phase 2 dirancang mendukung **plug-and-play loader IndoBERT fine-tuned** (otomatis digunakan jika folder artefak tersedia di `models/indobert_sop/`) serta membangun model **TF-IDF + LinearSVC/Calibrated SVM** terlatih pada `dataset_sop.csv` + skrip fine-tuning IndoBERT reproducible yang siap dijalankan. |
| **Artefak model LSTM & notebook eksperimen SVM/LSTM/IndoBERT/Chatbot** | Tidak ditemukan di disk lokal (hanya notebook mT5 & beberapa notebook mata kuliah lain di `D:\Downloads`). | Tidak dibuat ulang tanpa alasan; jika ditemukan nanti cukup disalin ke `research/notebooks/` dan `models/`. |

---

## 3. Audit Lingkungan Eksekusi (Hasil Verifikasi Terbaru)

| Komponen | Lokasi / Versi Terverifikasi | Status |
| :--- | :--- | :--- |
| **Anaconda Python (praktik-ai)** | `C:\Users\LENOVO\anaconda3\envs\praktik-ai\python.exe` (**Python 3.12.16**) | **Tersedia** — Digunakan sebagai base pembuatan `.venv` khusus proyek ini. |
| **Anaconda Python (base)** | `C:\Users\LENOVO\anaconda3\python.exe` (Python 3.14.6) | Tersedia (terlalu baru untuk beberapa pustaka DL; proyek memakai Python 3.12 via `.venv`). |
| **Node.js & npm** | `v22.20.0` / `npm 10.9.3` | **Tersedia** |
| **Git** | `2.51.0.windows.2` | **Tersedia** |
| **Ollama CLI & Model** | CLI `0.40.15`; manifest **`llama3.1:latest`** terverifikasi ada di `C:\Users\LENOVO\.ollama\models\manifests\registry.ollama.ai\library\llama3.1\latest` | **Model sudah terunduh** (daemon Ollama perlu aktif di host saat integrasi/pengujian live Phase 4). |
| **GPU CUDA** | `nvidia-smi` tidak ditemukan | **CPU-only / non-CUDA** — Inferensi lokal harus mempertimbangkan efisiensi CPU (TF-IDF+SVM sangat cepat di CPU; IndoBERT CPU opsional & configurable). |

---

## 4. Analisis Celah Teknis (*Technical Gap Analysis*) dari Prototipe Lama

| Aspek | Prototipe Lama (`transpiler-ai`) | Target Proyek Baru (`SOP-to-Flowchart Transpiler`) |
| :--- | :--- | :--- |
| **Pemisahan NLP & LLM** | Tidak ada (100% LLM langsung ke Mermaid) | NLP Classifier (3 kelas: `Tindakan`, `Kondisi`, `Informasi`) terpisah dari LLM Llama 3.1. |
| **Preprocessing Indonesia** | Tidak ada | Sentence/item splitter SOP + case folding, punctuation removal, stopword removal, stemming **Sastrawi**. |
| **Intermediate Representation** | Tidak ada | `FlowchartIR` berbasis JSON tervalidasi Pydantic. |
| **Keandalan Flowchart** | Rentan syntax error & node yatim | Graph Validator (Start, End, Decision >= 2 cabang, reachability, anti dead-end) + Mermaid Sanitizer. |
| **Error Handling** | Tidak ada | Penanganan eksplisit 8 kasus error + retry & self-repair LLM. |
| **Frontend** | Single-file HTML dasar (render saja) | UI web modern profesional: editor SOP, inspektor klasifikasi NLP, visualisasi Mermaid interaktif, editing, dan ekspor (SVG/PNG/MMD/JSON). |
| **Testing & Evaluasi** | Tidak ada | Unit test, integration test (`pytest`), dan skrip evaluasi metrik akademik reproducible. |
