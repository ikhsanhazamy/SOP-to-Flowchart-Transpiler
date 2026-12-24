# Asesmen CPMK0501 (TS) — Chatbot AI Agen NLP (SOP-to-Flowchart Transpiler)

Folder ini berisi paket pengumpulan untuk **Asesmen CPMK0501 (TS)**:

1. `intents_sop_transpiler.json` — Dataset intent berbahasa Indonesia bertema **SOP-to-Flowchart Transpiler** (11 intent × 20 pola = 220 pola, masing-masing 3 variasi respons).
2. `Chatbot_SOP_Transpiler_CPMK0501.ipynb` — Notebook Google Colab gabungan:
   - **Bagian 1:** Chatbot Basic Machine Learning (**Sastrawi + TF-IDF + Multinomial Naive Bayes**).
   - **Bagian 2:** Chatbot Deep Learning berbasis JSON Intents (**Tokenizer + Padding + Word Embedding + Bidirectional LSTM** dengan TensorFlow/Keras).
3. `chatbot_ml.py` — Versi skrip Python lokal untuk Bagian 1 (dapat dijalankan langsung di terminal).

## Cara Menjalankan & Mengumpulkan via Google Colab

1. Buka [https://colab.research.google.com](https://colab.research.google.com).
2. Upload file `Chatbot_SOP_Transpiler_CPMK0501.ipynb`.
3. Klik **Runtime → Run all**.
4. Saat cell pemuatan data berjalan, unggah `intents_sop_transpiler.json` (atau unggah lebih dulu ke panel *Files* sebelah kiri).
5. Tunggu seluruh cell selesai (sekitar 1–2 menit) hingga grafik *Accuracy/Loss*, *Confusion Matrix*, dan demo percakapan tampil lengkap.
6. Kumpulkan sesuai format dosen:
   - **Link Colab:** Klik **Share** → *Anyone with the link (Viewer)* → salin link.
   - **File `.ipynb` + `.json`:** Klik **File → Download → Download `.ipynb`** (output sudah tersimpan di dalamnya), lalu kumpulkan bersama `intents_sop_transpiler.json`.

## Menjalankan Chatbot ML Secara Lokal

```powershell
.\.venv\Scripts\python.exe research\chatbot_cpmk0501\chatbot_ml.py
```
