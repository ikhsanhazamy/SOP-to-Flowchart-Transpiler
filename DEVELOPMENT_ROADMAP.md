# DEVELOPMENT ROADMAP — SOP-to-Flowchart Transpiler

**Versi:** 2.0 (Seluruh Fase 1–8 Selesai — Siap Demo & Pengumpulan UAS CPMK0503)  
**Metodologi:** Pengembangan bertahap (*phased delivery*), setiap fase wajib disertai pengujian dan pembaruan dokumentasi sebelum lanjut ke fase berikutnya.

---

## Ringkasan Status Fase

| Fase | Nama Fase | Status | Keterangan |
| :--- | :--- | :--- | :--- |
| **Phase 1** | Codebase Audit | **Selesai** | Aset lokal ditemukan (`transpiler-ai`, `dataset_sop.csv`, `sop_dataset.csv`, `SOP_to_Logic_Transpiler.ipynb`) dan dikonsolidasi ke `research/`. |
| **Gate 1.5** | Artifact Ingestion & Environment Setup | **Selesai** | `.venv` Python 3.12.16 aktif beserta seluruh dependensi inti; `llama3.1:latest` terverifikasi ada di disk Ollama. |
| **Phase 2** | NLP Engine | **Selesai** | Preprocessing Sastrawi (SOP-aware), klasifikasi 3 kelas (`Tindakan`, `Kondisi`, `Informasi`) via TF-IDF Word+Char+BOS+SVM terlatih & terevaluasi (79% CV / 80% holdout), loader IndoBERT plug-and-play siap, API `/api/v1/health` & `/api/v1/classify` teruji. |
| **Phase 3** | Logical Parser | **Selesai** | Skema `FlowchartIR` (JSON), ekstraksi kondisi/cabang/loop/terminasi bahasa Indonesia, `SOPLogicalParser`, `FlowchartIRValidator`, endpoint `POST /api/v1/parse`, lulus 25/25 benchmark SOP Indonesia. |
| **Phase 4** | LLM Integration | **Selesai** | Integrasi Ollama Llama 3.1 (`ollama_client.py`, `prompts.py`, `structurer.py`, `POST /api/v1/structure`) dengan structured JSON output, validasi graf, retry & repair loop, serta fallback deterministik transparan. |
| **Phase 5** | Mermaid Generator | **Selesai** | Generator sintaks Mermaid.js (`backend/app/mermaid/generator.py`), sanitasi karakter khusus, `MermaidSyntaxValidator`, `TranspilerService`, serta endpoint `POST /api/v1/transpile`, `/api/v1/mermaid/render-from-ir`, `/api/v1/mermaid/validate`, dan `/api/v1/examples`. |
| **Phase 6** | Frontend Integration | **Selesai** | Web UI interaktif (`frontend/index.html`, `styles.css`, `app.js`) disajikan langsung oleh FastAPI: editor SOP, 5 preset contoh, inspektor NLP per kalimat, kanvas Mermaid zoom/pan, live editor Mermaid & IR JSON, indikator status Ollama/NLP, serta ekspor SVG/PNG/MMD/JSON. |
| **Phase 7** | Testing and Evaluation | **Selesai** | 75/75 unit & integration tests lulus (`pytest`), cakupan penuh 8 skenario error wajib, dan benchmark 25 SOP (`backend/scripts/evaluate_pipeline.py`) mencapai 100% validitas graf & sintaks Mermaid (70.46 ms rata-rata). |
| **Phase 8** | Final Documentation | **Selesai** | `README.md`, `docs/EVALUATION_REPORT.md`, dan panduan presentasi 10 menit `docs/PRESENTASI_UAS_CPMK0503.md` lengkap siap kumpul ke Padlet. |

---

## Detail Rencana Setiap Fase

### Phase 1 — Codebase Audit *(Selesai)*
- **Tujuan:** Memetakan kondisi nyata codebase, dependensi, artefak riset, dan lingkungan lokal sebelum melakukan perubahan kode apa pun.
- **Deliverables:**
  - `PROJECT_AUDIT.md`
  - `ARCHITECTURE.md`
  - `DEVELOPMENT_ROADMAP.md`
- **Temuan Kritis:** Workspace masih kosong (`0 files`) dan Python belum tersedia di `PATH`.

---

### Gate 1.5 — Artifact Ingestion & Environment Setup *(Prasyarat Phase 2)*
- **Tujuan:** Membuka seluruh blocker hasil audit tanpa mengulang riset yang sudah ada.
- **Pekerjaan:**
  1. Memindahkan / menyalin artefak riset eksisting ke workspace (`data/`, `models/`, `research/`, dan kode eksisting jika ada), lalu melakukan *delta audit* atas file yang masuk.
  2. Menyiapkan Python **3.10 atau 3.11**, membuat `.venv`, dan memasang dependensi dasar (`fastapi`, `uvicorn`, `pydantic`, `pytest`, `Sastrawi`, `scikit-learn`, `transformers`/`torch` atau `tensorflow` sesuai kompatibilitas artefak model).
  3. Memverifikasi layanan Ollama lokal (`ollama serve`) dan ketersediaan model `llama3.1`.
  4. Menginisialisasi Git (`.gitignore` dengan pengecualian `.venv/`, bobot model berukuran besar bila perlu, `.env`).
  5. Mengonfirmasi pilihan stack frontend untuk Phase 6.
- **Kriteria Selesai (DoD):** Python virtual environment aktif, `pytest` berjalan, status artefak riset tercatat jelas, dan keputusan arsitektur disetujui pengguna.

---

### Phase 2 — NLP Engine
- **Tujuan:** Membangun modul preprocessing dan klasifikasi 3 label (`Tindakan`, `Kondisi`, `Informasi`) yang modular, dapat dievaluasi, dan memanfaatkan artefak model eksisting.
- **Deliverables:**
  - `backend/app/nlp/segmenter.py`: segmentasi teks SOP bernomor/berpoin/paragraf menjadi daftar kalimat.
  - `backend/app/nlp/preprocessor.py`: *case folding*, *punctuation removal*, *stopword removal*, dan *Indonesian stemming* (**Sastrawi**).
  - `backend/app/nlp/base.py`: abstraksi antarmuka `BaseSOPClassifier`.
  - Implementasi adapter classifier sesuai artefak yang tersedia:
    - `indobert_classifier.py` (prioritas utama jika artefak fine-tuning `indobenchmark/indobert-base-p1` tersedia & kompatibel).
    - `svm_classifier.py` (baseline TF-IDF + SVM).
    - `lstm_classifier.py` (baseline Word Embedding + LSTM, bila artefak tersedia).
  - Skrip evaluasi model terukur (`scripts/evaluate_nlp.py`) menghasilkan metrik aktual (Accuracy, Macro/Weighted F1, Precision, Recall, Confusion Matrix) pada data uji.
- **Pengujian Wajib:** Unit test segmentasi SOP, preprocessing Sastrawi, inferensi 3 kelas, penanganan input kosong/tidak valid, serta penanganan artefak model yang hilang.

---

### Phase 3 — Logical Parser & Graph Validator
- **Tujuan:** Mengubah deretan kalimat berlabel NLP menjadi representasi struktur logika SOP (*Intermediate Representation* / Draft IR JSON) dan menegakkan aturan reliabilitas graf.
- **Deliverables:**
  - `backend/app/schemas/ir.py`: Skema Pydantic untuk IR JSON (`nodes`, `edges`, `sentences`, `metadata`).
  - `backend/app/parser/logical_parser.py`:
    - Pengurutan langkah `Tindakan`.
    - Deteksi struktur kondisional (`Kondisi`: *jika/apabila/bila/selama/kecuali*) dan pemetaan cabang positif/negatif.
    - Penautan kalimat `Informasi` sebagai catatan/atribut pendukung agar tidak merusak alur utama.
    - Pembuatan `start` dan `end` node otomatis.
  - `backend/app/validation/graph_validator.py`:
    - Deteksi kondisi tanpa cabang (`< 2` outgoing edges).
    - Deteksi proses tanpa tujuan akhir (*dead-end* / tidak terhubung ke `end`).
    - Deteksi *orphan node*, *invalid edge target*, dan siklus tanpa pintu keluar.
- **Pengujian Wajib:** Unit test untuk SOP linear, SOP dengan 1 percabangan, percabangan bertingkat, kondisi tanpa cabang eksplisit, dan proses tanpa ujung.

---

### Phase 4 — LLM Integration (Ollama Llama 3.1)
- **Tujuan:** Mengintegrasikan Ollama Llama 3.1 untuk memahami konteks SOP dan menyempurnakan IR JSON hasil NLP + Logical Parser secara terkontrol.
- **Deliverables:**
  - `backend/app/llm/ollama_client.py`: Async client ke Ollama REST API (`/api/chat` / `/api/generate`, `/api/tags`) dengan timeout dan pengecekan model.
  - `backend/app/llm/prompts.py`: Prompt terstruktur Bahasa Indonesia yang memaksa keluaran sesuai IR JSON schema serta *repair prompt* berbasis daftar error dari `GraphValidator`.
  - `backend/app/llm/orchestrator.py`:
    - Structured JSON parsing & Pydantic validation.
    - Retry mechanism (maks. 2–3 kali) saat JSON tidak valid atau gagal validasi graf.
    - Graceful error handling untuk koneksi Ollama terputus dan model tidak tersedia, ditambah opsi fallback deterministik dari Logical Parser.
- **Pengujian Wajib:** Unit test dengan mock response Ollama (valid JSON, malformed JSON -> retry sukses, gagal setelah max retry, connection refused, model not found) + integration test terhadap Ollama lokal saat aktif.

---

### Phase 5 — Mermaid Generator & FastAPI Layer
- **Tujuan:** Mengonversi IR JSON tervalidasi menjadi sintaks Mermaid.js yang aman dan mengekspos seluruh pipeline melalui REST API FastAPI.
- **Deliverables:**
  - `backend/app/mermaid/generator.py`: Mapping tipe node (`start`, `end`, `process`, `decision`), sanitasi karakter khusus Mermaid, dukungan arah `TD`/`LR`.
  - `backend/app/mermaid/validator.py`: Validasi sintaks Mermaid (header, ID node aman, keseimbangan delimiter, tidak ada edge menuju ID tak dikenal).
  - `backend/app/services/transpiler_service.py`: Orkestrasi end-to-end NLP -> Parser -> LLM -> Validator -> Mermaid.
  - `backend/app/main.py` dan routers `/api/v1/health`, `/api/v1/nlp/classify`, `/api/v1/transpile`, `/api/v1/mermaid/render-from-ir`, `/api/v1/mermaid/validate`.
- **Pengujian Wajib:** Unit test generator & sanitasi karakter khusus (tanda kutip, kurung, titik koma, newline) + FastAPI `TestClient` integration tests untuk seluruh endpoint dan 8 skenario error wajib.

---

### Phase 6 — Frontend Integration
- **Tujuan:** Menyediakan antarmuka web modern dan interaktif yang terhubung dengan FastAPI backend.
- **Deliverables:**
  - Editor teks SOP dengan contoh template SOP Bahasa Indonesia.
  - Panel hasil klasifikasi NLP per kalimat (badge warna `Tindakan`, `Kondisi`, `Informasi` + skor confidence) untuk transparansi dan nilai akademik.
  - Visualisasi flowchart interaktif menggunakan **Mermaid.js** (*zoom, pan, direction toggle TD/LR*).
  - Mode live editing kode Mermaid / node dengan validasi real-time dan penangkapan syntax error.
  - Fitur ekspor diagram (**SVG**, **PNG**, dan **kode Mermaid `.mmd` / Markdown**).
  - Indikator status kesehatan sistem (model NLP aktif & status koneksi Ollama) serta pesan error yang informatif.
- **Pengujian Wajib:** Build verification, uji interaksi UI end-to-end (input kosong, SOP normal, SOP bercabang, edit diagram, ekspor file, simulasi Ollama offline).

---

### Phase 7 — Testing and Evaluation
- **Tujuan:** Memastikan keandalan sistem secara menyeluruh serta menghasilkan data evaluasi empiris untuk kebutuhan akademik universitas.
- **Deliverables:**
  - Suite `pytest` lengkap (unit + integration) dengan cakupan seluruh 8 skenario error wajib.
  - Evaluasi kuantitatif klasifikasi NLP: perbandingan metrik aktual **TF-IDF + SVM** vs **Word Embedding + LSTM** vs **IndoBERT Fine-Tuning** pada dataset SOP.
  - Evaluasi end-to-end pipeline transpiler pada kumpulan sampel SOP uji (tingkat validitas JSON, tingkat validitas sintaks Mermaid, kelengkapan node & cabang, waktu inferensi, serta perbandingan mode *Hybrid NLP+LLM* vs *Deterministic Fallback*).
- **Aturan Ketat:** Seluruh angka metrik wajib berasal dari eksekusi nyata pada dataset dan sistem; tidak ada angka estimasi atau fabrikasi.

---

### Phase 8 — Final Documentation
- **Tujuan:** Menyiapkan dokumentasi lengkap siap presentasi akademik dan publikasi portofolio profesional.
- **Deliverables:**
  - Pembaruan `README.md` (gambaran proyek, arsitektur, prasyarat, panduan instalasi, cara menjalankan backend/frontend/Ollama, tangkapan layar).
  - Pembaruan `ARCHITECTURE.md` agar 100% selaras dengan implementasi final.
  - Laporan Evaluasi Akademik (`docs/EVALUATION_REPORT.md`) berisi metodologi, hasil komparasi model NLP, dan analisis performa transpiler.
  - Panduan API & pengguna (`docs/USER_GUIDE.md` dan spesifikasi OpenAPI dari FastAPI).

---

## Keputusan yang Diperlukan Sebelum Melanjutkan

Mohon konfirmasi pengguna atas 4 poin berikut sebelum tim memulai **Gate 1.5 & Phase 2**:

1. **Lokasi Artefak Eksisting:** Apakah dataset SOP 3 label, notebook eksperimen, model IndoBERT/SVM/LSTM, atau kode aplikasi sebelumnya sudah tersedia untuk disalin ke workspace `d:\Coding\SOP-to-Flowchart Transpiler`?
2. **Lingkungan Python:** Di mana lokasi instalasi Python yang ingin digunakan (mis. instalasi Python 3.10/3.11 baru, atau environment Conda/venv yang sudah ada di mesin Anda)?
3. **Status Ollama & Llama 3.1:** Apakah layanan Ollama lokal sudah terpasang model `llama3.1` (mis. `llama3.1:8b`), dan apakah spesifikasi RAM/VRAM mesin memadai untuk menjalankan IndoBERT + Llama 3.1 secara bersamaan?
4. **Pilihan Stack Frontend (untuk Phase 6):** Apakah Anda memilih **Opsi A (React + TypeScript + Vite + Tailwind + Mermaid.js)** atau **Opsi B (HTML/CSS/Vanilla JS disajikan FastAPI)**?
