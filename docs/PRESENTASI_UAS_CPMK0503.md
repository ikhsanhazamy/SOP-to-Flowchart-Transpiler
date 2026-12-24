# Script Lengkap Take Video Presentasi UAS — Asesmen CPMK0503 (Target 9–10 Menit)

**Produk NLP Agent:** **SOP-to-Flowchart Transpiler**  
**Batas Maksimal:** **10 menit** *(target script ini **9 menit 15 detik** agar aman tidak melewati batas, dengan kecepatan bicara santai ~130 kata/menit)*  
**Batas Pengumpulan Padlet:** **Sabtu, 26 Desember 2026, pukul 23:59 WIB**

---

## Persiapan 1 Menit Sebelum Tekan "Record"
1. Jalankan server lewat klik 2x `run_app.bat` (atau terminal `uvicorn`), pastikan http://127.0.0.1:8000/ sudah terbuka penuh di browser (Chrome/Edge, zoom 100%).
2. *(Opsional)* Buka juga 2 tab cadangan di browser:
   - Tab 1: http://127.0.0.1:8000/ (Web UI Utama)
   - Tab 2: http://127.0.0.1:8000/docs (Swagger API Docs)
3. Siapkan editor VS Code di latar belakang jika ingin sekilas memperlihatkan struktur folder proyek.

---

## Timeline & Script Narasi Lengkap (Siap Baca Langsung)

### BAGIAN 1 — Pembukaan & Latar Belakang Masalah (`00:00 – 01:15` | 1 menit 15 detik)
> **[LAYAR: Slide 1 / Halaman Utama Web UI `http://127.0.0.1:8000/`]**

"Assalamu'alaikum warahmatullahi wabarakatuh / Selamat pagi/siang/sore Bapak/Ibu dosen dan teman-teman.  
Perkenalkan, nama saya **[Nama Anda]**, NIM **[NIM Anda]**. Pada kesempatan ini saya akan mempresentasikan sekaligus mendemokan produk **NLP Agent** untuk Asesmen UAS **CPMK0503**, yaitu **SOP-to-Flowchart Transpiler**.

Permasalahan yang ingin diselesaikan oleh agen ini sangat dekat dengan dunia kerja dan akademik: dokumen *Standard Operating Procedure* atau **SOP** umumnya ditulis dalam bentuk paragraf teks panjang. Membaca alur percabangan dan pengulangan dari teks panjang membutuhkan waktu lama, sementara menggambar flowchart secara manual di Visio atau Draw.io memakan waktu dan rawan inkonsistensi.

Oleh karena itu, saya merancang **SOP-to-Flowchart Transpiler** — sebuah agen NLP berbasis Python dan *pre-trained model* yang menerima teks SOP berbahasa Indonesia, memahami struktur logikanya secara otomatis, memvalidasi keutuhan graf-nya, dan langsung merendernya menjadi flowchart profesional siap pakai."

---

### BAGIAN 2 — Desain Arsitektur Hibrida NLP Agent (`01:15 – 02:45` | 1 menit 30 detik)
> **[LAYAR: Diagram Arsitektur di `ARCHITECTURE.md` / Slide Arsitektur]**

"Sebelum membangun sistem ini, pada tahap riset awal kami sempat mencoba pendekatan *end-to-end seq2seq* dengan melakukan fine-tuning model **`google/mt5-small`** langsung dari teks SOP ke kode Mermaid. Hasil evaluasinya ternyata **0 dari 5 sampel (0%)** menghasilkan sintaks Mermaid yang valid karena outputnya rusak oleh token sentinel.

Dari temuan ilmiah tersebut, kami merancang **arsitektur hibrida modular** yang memisahkan tugas NLP, logika graf, dan LLM melalui **6 tahap utama**:

1. **Tahap 1 — Preprocessing Bahasa Indonesia:** Memecah dokumen SOP menjadi kalimat terurut, lalu melakukan *case folding*, pembersihan tanda baca, *SOP-aware stopword removal*, dan *stemming* menggunakan **Sastrawi**.
2. **Tahap 2 — NLP Classification Engine:** Mengklasifikasikan setiap kalimat SOP ke dalam **3 kategori**: **`Tindakan`** (langkah proses), **`Kondisi`** (titik percabangan), dan **`Informasi`** (aturan atau catatan non-prosedural) menggunakan **TF-IDF + Linear SVM** yang juga sudah mendukung *plug-and-play* *pre-trained* **IndoBERT**.
3. **Tahap 3 — Logical Parser:** Menerjemahkan kalimat berlabel menjadi kontrak data terstruktur **Flowchart Intermediate Representation (IR) JSON**, termasuk mendeteksi percabangan antonim (*ya/tidak*, *menyetujui/menolak*, *lengkap/tidak lengkap*) serta panah pengulangan (*loop*).
4. **Tahap 4 — Pre-trained LLM Reasoning (Ollama Llama 3.1):** Secara opsional menyempurnakan IR JSON dengan mekanisme **validation & self-repair retry loop** hingga 3 percobaan, dilengkapi **Deterministic Fallback** yang transparan apabila layanan Ollama sedang offline.
5. **Tahap 5 — Graph Reliability Validator & Mermaid Generator:** Menegakkan 7 aturan keandalan graf — wajib ada tepat satu `Mulai`, minimal satu `Selesai`, setiap keputusan wajib punya minimal 2 cabang unik, bebas *orphan node*, dan bebas jalur buntu (*dead-end*) — lalu mengekspornya ke kode **Mermaid.js** tervalidasi.
6. **Tahap 6 — Web UI & Precision Visio Orthogonal Renderer:** Merender IR JSON menjadi diagram flowchart bergaya Microsoft Visio dengan garis siku 90 derajat yang bersih, interaktif, dan bisa diekspor."

---

### BAGIAN 3 — Dataset Asli (Primer/Sekunder Hugging Face) & Evaluasi Model NLP (`02:45 – 04:15` | 1 menit 30 detik)
> **[LAYAR: Buka Web UI → Klik Tab `Dataset HF` di kanan atas]**

"Sebagai sebuah NLP Agent, komponen yang sangat penting tentu saja adalah **data**. Di sini kami menggunakan **data sekunder publik asli dari Hugging Face tanpa modifikasi teks**, ditambah data berlabel untuk pelatihan model klasifikasi:

1. **Data Latih & Uji Supervised (`dataset_sop.csv`):** 100 kalimat SOP Bahasa Indonesia berlabel 3 kelas (`48 Tindakan`, `33 Kondisi`, `19 Informasi`).  
   Pada studi ablasi, kami menemukan bahwa *stopword removal* standar Sastrawi justru menghapus kata logika penting seperti *'jika'* dan *'tidak'*, sehingga akurasi baseline hanya **56%**. Setelah kami terapkan *SOP-aware stopwords* serta fitur *word + char n-gram + penanda awal kalimat*, akurasi 5-fold cross-validation naik signifikan **+23 poin menjadi 79%**, akurasi holdout **80%**, dan yang paling krusial: **Recall kelas `Kondisi` mencapai 97%**.
2. **Data Sekunder Publik Asli dari Hugging Face (674 record, tanpa modifikasi):**
   - **[TUNJUK KARTU 1]** **`ghaniashafiqa/Dataset_Prosedur_Akademik`** — **178 prosedur akademik Bahasa Indonesia asli** (seperti pengajuan surat keterangan, KRS, cuti kuliah).
   - **[TUNJUK KARTU 2]** **`ColosseumofRome/wiki_lingua` konfigurasi `indonesian`** — **300 panduan prosedural asli dari `id.wikihow.com`** (diambil dari korpus resmi 16.308 artikel paper *WikiLingua* EMNLP 2020).
   - **[TUNJUK KARTU 3]** **`RonnieAllen/mermaid-flowchart-dataset`** — **196 diagram flowchart Mermaid asli** untuk menguji ketangguhan validator sintaks kami.
3. **Gold Benchmark Lokal (`sop_dataset_mermaid.csv`):** 25 pasangan teks SOP Indonesia ke flowchart Mermaid referensi."

---

### BAGIAN 4 — Live Demo Produk NLP Agent (`04:15 – 07:45` | 3 menit 30 detik)
> **[LAYAR: Tetap di Web UI `http://127.0.0.1:8000/`]**

#### Demo 4A — Status Agen & Konversi SOP dengan Multi-Kondisi + Loop (`04:15 – 05:15`)
> **[KLIK: Tunjuk badge status kanan atas → Pilih Preset 1 `SOP Kalibrasi & Penimbangan Serbuk` → Klik `Muat` → Klik `Konversi ke Flowchart`]**

"Sekarang mari kita lihat demo produknya secara langsung. Di pojok kanan atas terdapat indikator kesehatan agen secara *real-time* — di sini terlihat **NLP: TF-IDF+SVM Siap**, dan status **Ollama Llama 3.1** (*siap* atau *offline dengan fallback aktif*).

Pertama, saya pilih preset **SOP Kalibrasi & Penimbangan Serbuk** yang memiliki 2 percabangan dan 2 pengulangan (*loop*), lalu klik **Konversi ke Flowchart**.  
Dalam hitungan kurang dari 100 milidetik, flowchart langsung terbentuk rapi dengan simbol standar: pil **Mulai** dan **Selesai**, kotak **Proses**, diamond **Keputusan**, garis panah siku 90 derajat berwarna hitam tajam, serta jalur *loop* kembali ke langkah pemeriksaan tanpa satu pun garis saling bertabrakan.

Kita juga bisa langsung klik tombol **`Arah: TD`** di toolbar untuk mengubah orientasinya menjadi **Horizontal (`LR`)**, mengganti tema visual (misalnya **Corporate Multi-Warna** atau **Visio Blue**), serta melakukan *zoom* dan geser kanvas."

#### Demo 4B — Transparansi Klasifikasi NLP & Preprocessing Sastrawi (`05:15 – 06:00`)
> **[KLIK: Tab `Inspeksi NLP`]**

"Untuk membuktikan bahwa agen ini benar-benar menjalankan tahapan NLP — bukan sekadar menempelkan teks ke LLM — kita bisa buka tab **Inspeksi NLP**.  
Di sini terlihat rincian per kalimat: teks SOP asli, hasil preprocessing **Sastrawi** di mana kata kunci kondisi seperti *'jika'* dan *'tidak'* tetap dipertahankan, badge kelas **`Tindakan`**, **`Kondisi`**, atau **`Informasi`**, beserta **skor *confidence*** masing-masing kalimat."

#### Demo 4C — Uji Langsung Data Asli dari Hugging Face (`06:00 – 06:45`)
> **[KLIK: Tab `Dataset HF` → Ketik `surat` atau pilih baris pertama `Prosedur Akademik ID` → Klik `Uji ke Flowchart`]**

"Sekarang mari kita uji agen pada **data nyata yang belum pernah dilihat saat pelatihan** langsung dari tab **Dataset HF**. Saya pilih salah satu SOP akademik asli dari **`ghaniashafiqa/Dataset_Prosedur_Akademik`**, lalu klik **Uji ke Flowchart**.  
Bisa kita lihat, agen langsung mengklasifikasikan kalimat prosedural aslinya, memisahkan kalimat **Informasi** ke panel catatan hijau di bawah kanvas agar tidak mengotori alur utama, dan merender flowchart validnya secara otomatis."

#### Demo 4D — Live Editing, Validasi Error & Ekspor (`06:45 – 07:45`)
> **[KLIK: Tab `Editor Mermaid` → Hapus 1 tanda `]` → Klik `Validasi Sintaks` → Kembalikan → Buka Tab `IR JSON` → Klik tombol `PNG` → Klik `Bersihkan` → Klik `Konversi ke Flowchart` pada input kosong]**

"Selanjutnya, agen ini dilengkapi fitur **Live Editing** dan **Error Handling** yang ketat:
- Di tab **Editor Mermaid**, jika pengguna tidak sengaja membuat kesalahan sintaks — misalnya saya hapus satu kurung tutup `]` lalu klik **Validasi Sintaks** — sistem langsung mendeteksi kesalahan beserta nomor barisnya.
- Di tab **IR JSON**, kita bisa melihat kontrak data JSON *Intermediate Representation* dan merender ulang diagram tanpa memanggil ulang LLM.
- Hasil akhirnya bisa langsung diekspor menjadi file **PNG resolusi tinggi**, **SVG**, kode **`.mmd`**, maupun **`.ir.json`** untuk dimasukkan ke laporan SOP nyata.
- Terakhir, jika saya kosongkan editor lalu klik **Konversi ke Flowchart**, agen menolak dengan pesan error terstruktur **`EMPTY_SOP_INPUT`** tanpa pernah *crash*."

---

### BAGIAN 5 — Hasil Evaluasi Menyeluruh & Pengujian (`07:45 – 08:45` | 1 menit)
> **[LAYAR: Slide Ringkasan Evaluasi / `docs/EVALUATION_REPORT.md` / Tab `/docs` Swagger API]**

"Berikut ringkasan hasil evaluasi empiris secara keseluruhan:
1. **Pada Gold Benchmark 25 SOP Indonesia:** Validitas graf dan sintaks Mermaid mencapai **25 dari 25 (100%)**, jauh melampaui eksperimen baseline `mT5-small` yang hanya **0%**, dengan rata-rata waktu proses **70 milidetik** di CPU.
2. **Pada Uji Generalisasi 674 Data Sekunder Asli Hugging Face (Zero-Shot):**
   - **178/178 (100%)** valid pada *Dataset Prosedur Akademik Indonesia* (499 kalimat nyata, rata-rata 80 ms).
   - **300/300 (100%)** valid pada *WikiLingua / WikiHow Indonesia* (1.566 kalimat nyata, rata-rata 147 ms).
   - **196/196 (100%)** diagram eksternal diterima oleh `MermaidSyntaxValidator`.
3. **Reliabilitas Perangkat Lunak:** Seluruh **77 unit & integration test** menggunakan `pytest` lulus **100%**, mencakup seluruh **8 skenario error wajib** (input kosong, input tidak valid, Ollama offline, model tidak ditemukan, JSON LLM rusak, sintaks Mermaid error, kondisi tanpa 2 cabang, dan proses buntu)."

---

### BAGIAN 6 — Penutup & Pengembangan Lanjutan (`08:45 – 09:15` | 30 detik)
> **[LAYAR: Kembali ke Web UI menampilkan Flowchart Rapi / Slide Penutup]**

"Sebagai penutup, produk **SOP-to-Flowchart Transpiler** telah berhasil mengimplementasikan NLP Agent secara *end-to-end* mulai dari preprocessing Sastrawi, klasifikasi 3 kelas, *Logical Parser*, integrasi *pre-trained* Llama 3.1 dengan *fallback*, validasi graf, hingga visualisasi Visio ortogonal dan eksplorasi dataset Hugging Face.

Untuk pengembangan selanjutnya, akurasi kelas `Informasi` dapat ditingkatkan lagi dengan menambah data latih berlabel serta menjalankan *fine-tuning* **IndoBERT** pada GPU, yang *loader*-nya sudah kami siapkan secara *plug-and-play* di backend.

Demikian presentasi dan demo produk NLP Agent dari saya. Terima kasih atas perhatian Bapak/Ibu dosen dan teman-teman. Wassalamu'alaikum warahmatullahi wabarakatuh."

---

## Ringkasan Kontrol Waktu (Agar Tidak Lewat 10 Menit)
| Bagian | Durasi | Akumulasi |
| :--- | :---: | :---: |
| 1. Pembukaan & Masalah | 1:15 | `01:15` |
| 2. Arsitektur Hibrida 6 Tahap | 1:30 | `02:45` |
| 3. Dataset Asli Hugging Face & Ablasi NLP | 1:30 | `04:15` |
| 4. Live Demo Web UI (Preset, Inspeksi NLP, Dataset HF, Error & Ekspor) | 3:30 | `07:45` |
| 5. Ringkasan Evaluasi Empiris & 77 Tests | 1:00 | `08:45` |
| 6. Penutup & Pengembangan Lanjutan | 0:30 | **`09:15`** |
