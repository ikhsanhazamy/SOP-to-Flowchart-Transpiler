"""Generate concise, demo-focused 5-slide 16:9 PowerPoint (.pptx) for UAS CPMK0503.

Time budget (~9m 15s total, safely under 10-minute max):
- Slides 1-3 : ~2m 45s (Intro, Architecture, Hugging Face Data & NLP)
- Slide 4    : ~5m 30s (Extended Live Demo of Web UI + Ollama + HF Dataset)
- Slide 5    : ~1m 00s (Empirical Summary KPIs & Closing)

Output:
    docs/Presentasi_UAS_CPMK0503_SOP_to_Flowchart_Transpiler.pptx
"""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_PPTX = (
    PROJECT_ROOT
    / "docs"
    / "Presentasi_UAS_CPMK0503_Demo_Focus_5Slide.pptx"
)

# Color Palette (Corporate / Visio Presentation Blue)
C_NAVY = RGBColor(15, 23, 42)         # #0F172A
C_NAVY_SOFT = RGBColor(30, 41, 59)    # #1E293B
C_BLUE = RGBColor(37, 99, 235)        # #2563EB
C_VISIO = RGBColor(59, 130, 246)      # #3B82F6
C_VISIO_DEEP = RGBColor(46, 117, 182) # #2E75B6
C_BLUE_SOFT = RGBColor(239, 246, 255) # #EFF6FF
C_BLUE_BORDER = RGBColor(191, 219, 254)
C_EMERALD = RGBColor(5, 150, 105)     # #059669
C_EMERALD_SOFT = RGBColor(236, 253, 245)
C_AMBER = RGBColor(217, 119, 6)       # #D97706
C_AMBER_SOFT = RGBColor(255, 251, 235)
C_ROSE = RGBColor(220, 38, 38)        # #DC2626
C_ROSE_SOFT = RGBColor(254, 242, 242)
C_BG = RGBColor(248, 250, 252)        # #F8FAFC
C_WHITE = RGBColor(255, 255, 255)
C_TEXT = RGBColor(15, 23, 42)
C_MUTED = RGBColor(71, 85, 105)       # #475569
C_LIGHT_BORDER = RGBColor(203, 213, 225)

FONT = "Segoe UI"


def set_slide_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text.strip()


def add_textbox(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str,
    *,
    font_size: int = 14,
    bold: bool = False,
    color: RGBColor = C_TEXT,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
) -> None:
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = FONT
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color


def add_rect(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    *,
    fill: RGBColor = C_WHITE,
    border: RGBColor | None = C_LIGHT_BORDER,
    border_pt: float = 1.0,
    shape_type=MSO_SHAPE.ROUNDED_RECTANGLE,
    radius: float | None = 0.06,
):
    shp = slide.shapes.add_shape(
        shape_type, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if border is not None:
        shp.line.color.rgb = border
        shp.line.width = Pt(border_pt)
    else:
        shp.line.fill.background()
    if shape_type == MSO_SHAPE.ROUNDED_RECTANGLE and radius is not None:
        shp.adjustments[0] = radius
    return shp


def add_header(slide, badge: str, title: str, subtitle: str, page_num: int, total_pages: int) -> None:
    set_slide_bg(slide, C_BG)
    add_rect(slide, 0, 0, 13.333, 0.09, fill=C_BLUE, border=None, shape_type=MSO_SHAPE.RECTANGLE)

    pill = add_rect(slide, 0.6, 0.28, 3.1, 0.30, fill=C_BLUE_SOFT, border=C_BLUE_BORDER, radius=0.45)
    p = pill.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = badge.upper()
    r.font.name = FONT
    r.font.size = Pt(9.5)
    r.font.bold = True
    r.font.color.rgb = C_BLUE

    add_textbox(
        slide, 11.6, 0.28, 1.15, 0.30,
        f"{page_num} / {total_pages}",
        font_size=11, bold=True, color=C_MUTED, align=PP_ALIGN.RIGHT,
    )

    add_textbox(slide, 0.6, 0.62, 11.8, 0.48, title, font_size=26, bold=True, color=C_NAVY)
    add_textbox(slide, 0.6, 1.12, 12.0, 0.34, subtitle, font_size=13, color=C_MUTED)

    add_rect(slide, 0.6, 7.08, 12.133, 0.015, fill=C_LIGHT_BORDER, border=None, shape_type=MSO_SHAPE.RECTANGLE)
    add_textbox(
        slide, 0.6, 7.14, 9.0, 0.28,
        "SOP-to-Flowchart Transpiler • Asesmen CPMK0503 (UAS) — Produk NLP Agent",
        font_size=9.5, color=C_MUTED,
    )
    add_textbox(
        slide, 9.8, 7.14, 2.93, 0.28,
        "Desember 2026",
        font_size=9.5, color=C_MUTED, align=PP_ALIGN.RIGHT,
    )


def build_presentation() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    total_slides = 5

    # =========================================================================
    # SLIDE 1 — COVER (00:00 - 00:30)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, C_NAVY)

    add_rect(s1, 8.65, 0, 4.683, 7.5, fill=C_NAVY_SOFT, border=None, shape_type=MSO_SHAPE.RECTANGLE)
    add_rect(s1, 0, 0, 0.16, 7.5, fill=C_BLUE, border=None, shape_type=MSO_SHAPE.RECTANGLE)

    b1 = add_rect(s1, 0.85, 0.95, 4.5, 0.38, fill=RGBColor(30, 58, 138), border=C_VISIO, radius=0.45)
    p = b1.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = "ASESMEN CPMK0503 (UAS) • PRODUK NLP AGENT"
    r.font.name = FONT
    r.font.size = Pt(10.5)
    r.font.bold = True
    r.font.color.rgb = RGBColor(191, 219, 254)

    add_textbox(
        s1, 0.85, 1.55, 7.4, 1.45,
        "SOP-to-Flowchart\nTranspiler",
        font_size=48, bold=True, color=C_WHITE,
    )
    add_textbox(
        s1, 0.85, 3.25, 7.3, 1.15,
        "Agen NLP Hibrida untuk Mengonversi Teks SOP Bahasa Indonesia Menjadi Flowchart Visio Ortogonal & Mermaid.js Tervalidasi",
        font_size=16, color=RGBColor(203, 213, 225),
    )

    stack_items = ["Python + FastAPI", "Sastrawi + SVM / IndoBERT", "Ollama Llama 3.1", "Hugging Face Datasets"]
    sx = 0.85
    for label in stack_items:
        w = len(label) * 0.088 + 0.38
        pill = add_rect(s1, sx, 4.62, w, 0.36, fill=RGBColor(30, 41, 59), border=RGBColor(71, 85, 105), radius=0.45)
        p = pill.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = label
        r.font.name = FONT
        r.font.size = Pt(10)
        r.font.bold = True
        r.font.color.rgb = RGBColor(147, 197, 253)
        sx += w + 0.14

    add_rect(s1, 0.85, 5.52, 7.1, 1.15, fill=RGBColor(23, 33, 54), border=RGBColor(51, 65, 85), radius=0.1)
    add_textbox(s1, 1.1, 5.68, 6.6, 0.32, "Disusun & Dipresentasikan Oleh:", font_size=10.5, color=RGBColor(148, 163, 184))
    add_textbox(s1, 1.1, 6.02, 6.6, 0.48, "[Nama Lengkap Anda]   |   NIM: [NIM Anda]", font_size=16, bold=True, color=C_WHITE)

    # Miniature Visio Flowchart graphic on right
    def cover_node(x, y, w, h, text, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE, fill=C_VISIO_DEEP, rad=0.12):
        shp = add_rect(s1, x, y, w, h, fill=fill, border=RGBColor(147, 197, 253), border_pt=1.2, shape_type=shape_type, radius=rad)
        tf_n = shp.text_frame
        tf_n.word_wrap = True
        tf_n.vertical_anchor = MSO_ANCHOR.MIDDLE
        p_n = tf_n.paragraphs[0]
        p_n.alignment = PP_ALIGN.CENTER
        r_n = p_n.add_run()
        r_n.text = text
        r_n.font.name = FONT
        r_n.font.size = Pt(11)
        r_n.font.bold = True
        r_n.font.color.rgb = C_WHITE

    cover_node(10.05, 0.95, 1.85, 0.54, "Mulai", MSO_SHAPE.ROUNDED_RECTANGLE, C_EMERALD, rad=0.5)
    add_rect(s1, 10.95, 1.50, 0.04, 0.45, fill=RGBColor(148, 163, 184), border=None, shape_type=MSO_SHAPE.RECTANGLE)
    cover_node(9.45, 1.98, 3.05, 0.72, "NLP Classifier (3 Kelas)\nTindakan • Kondisi • Informasi", MSO_SHAPE.ROUNDED_RECTANGLE, C_VISIO_DEEP, rad=0.1)
    add_rect(s1, 10.95, 2.72, 0.04, 0.42, fill=RGBColor(148, 163, 184), border=None, shape_type=MSO_SHAPE.RECTANGLE)
    cover_node(9.75, 3.16, 2.45, 1.05, "Graf Valid &\nBebas Buntu?", MSO_SHAPE.DIAMOND, C_BLUE, rad=None)
    add_rect(s1, 10.95, 4.23, 0.04, 0.46, fill=RGBColor(148, 163, 184), border=None, shape_type=MSO_SHAPE.RECTANGLE)
    add_textbox(s1, 11.08, 4.30, 0.6, 0.28, "Ya", font_size=10, bold=True, color=RGBColor(110, 231, 183))
    cover_node(9.45, 4.72, 3.05, 0.72, "Flowchart Visio 90°\n& Kode Mermaid Valid", MSO_SHAPE.ROUNDED_RECTANGLE, C_VISIO_DEEP, rad=0.1)
    add_rect(s1, 10.95, 5.46, 0.04, 0.45, fill=RGBColor(148, 163, 184), border=None, shape_type=MSO_SHAPE.RECTANGLE)
    cover_node(10.05, 5.95, 1.85, 0.54, "Selesai", MSO_SHAPE.ROUNDED_RECTANGLE, C_EMERALD, rad=0.5)

    add_notes(
        s1,
        "[00:00 - 00:30 | 30 detik]\n"
        "Assalamu'alaikum / Selamat pagi Bapak/Ibu dosen. Saya [Nama Anda], NIM [NIM Anda].\n"
        "Hari ini saya presentasikan produk NLP Agent UAS CPMK0503: SOP-to-Flowchart Transpiler — agen berbasis Python, "
        "Sastrawi, pre-trained Llama 3.1 via Ollama, dan dataset Hugging Face yang mengonversi teks SOP Bahasa Indonesia "
        "menjadi flowchart profesional. Presentasi singkat lalu langsung fokus ke live demo lengkap.",
    )

    # =========================================================================
    # SLIDE 2 — MASALAH & ARSITEKTUR HIBRIDA 6 TAHAP (00:30 - 01:45)
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header(
        s2,
        "1. Konsep & Arsitektur • 01:15",
        "Masalah Nyata & Arsitektur Hibrida 6 Tahap",
        "Mengatasi SOP teks panjang dan kegagalan seq2seq mT5-small (0% valid) menjadi 100% valid lewat kontrak IR JSON.",
        2,
        total_slides,
    )

    # Top compact contrast banner
    add_rect(s2, 0.6, 1.62, 5.9, 0.92, fill=C_ROSE_SOFT, border=RGBColor(254, 202, 202), radius=0.08)
    add_textbox(s2, 0.8, 1.70, 5.5, 0.28, "Masalah & Eksperimen Awal Gagal", font_size=12, bold=True, color=C_ROSE)
    add_textbox(
        s2, 0.8, 1.98, 5.5, 0.48,
        "SOP teks panjang sulit dibaca cepat • Buat manual lambat • Fine-tuning mT5-small langsung ke Mermaid gagal 0/5 (0% valid).",
        font_size=11, color=C_TEXT,
    )

    add_textbox(s2, 6.5, 1.85, 0.35, 0.42, "→", font_size=22, bold=True, color=C_BLUE, align=PP_ALIGN.CENTER)

    add_rect(s2, 6.85, 1.62, 5.88, 0.92, fill=C_EMERALD_SOFT, border=RGBColor(167, 243, 208), radius=0.08)
    add_textbox(s2, 7.05, 1.70, 5.5, 0.28, "Solusi Agen NLP Hibrida (100% Valid)", font_size=12, bold=True, color=C_EMERALD)
    add_textbox(
        s2, 7.05, 1.98, 5.5, 0.48,
        "Memisahkan NLP Classifier, Logical Parser, Ollama Llama 3.1 (retry + fallback), dan Graph Validator via FlowchartIR JSON.",
        font_size=11, color=C_TEXT,
    )

    # 6-Stage Pipeline Grid (2 rows x 3 cols)
    stages = [
        ("01", "Preprocessing Sastrawi", "Segmentasi kalimat, case folding, SOP-aware stopwords (jaga 'jika', 'tidak'), stemming.", C_BLUE),
        ("02", "NLP Classifier (3 Kelas)", "TF-IDF+SVM & loader IndoBERT → Tindakan, Kondisi, Informasi + confidence.", C_BLUE),
        ("03", "Logical Parser → IR", "Susun FlowchartIR JSON, deteksi antonim (setuju/tolak), loop, & catatan Informasi.", C_VISIO_DEEP),
        ("04", "Ollama Llama 3.1", "Pre-trained LLM menyempurnakan IR (3x self-repair loop) + Deterministic Fallback.", C_EMERALD),
        ("05", "Graph & Mermaid Validator", "7 invarian graf (Start, End, Decision ≥2 cabang, anti dead-end) + sanitasi Mermaid.", C_AMBER),
        ("06", "Visio 90° Web UI", "Render garis siku 90°, Live Editor Mermaid/IR, Tab Dataset HF, ekspor PNG/SVG/MMD.", C_NAVY),
    ]
    for idx, (num, stitle, desc, accent) in enumerate(stages):
        row = idx // 3
        col = idx % 3
        x = 0.6 + col * 4.18
        y = 2.82 + row * 1.98
        add_rect(s2, x, y, 3.78, 1.70, fill=C_WHITE, border=C_LIGHT_BORDER, radius=0.06)
        add_rect(s2, x, y, 3.78, 0.08, fill=accent, border=None, shape_type=MSO_SHAPE.RECTANGLE)
        nb = add_rect(s2, x + 0.16, y + 0.20, 0.44, 0.38, fill=accent, border=None, radius=0.2)
        p = nb.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = num
        r.font.name = FONT
        r.font.size = Pt(11)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

        add_textbox(s2, x + 0.70, y + 0.22, 2.94, 0.36, stitle, font_size=13, bold=True, color=C_NAVY)
        add_textbox(s2, x + 0.16, y + 0.68, 3.46, 0.90, desc, font_size=11, color=C_MUTED)
        if col < 2:
            add_textbox(s2, x + 3.78, y + 0.62, 0.40, 0.45, "→", font_size=22, bold=True, color=C_BLUE, align=PP_ALIGN.CENTER)

    add_notes(
        s2,
        "[00:30 - 01:45 | 1 menit 15 detik]\n"
        "Masalahnya: SOP berbentuk paragraf panjang sulit dibaca cepat dan membuat flowchart manual lambat.\n"
        "Pada riset awal, fine-tuning seq2seq mT5-small langsung ke Mermaid gagal 0/5 (0% valid).\n"
        "Maka kami membangun arsitektur hibrida 6 tahap: 1) Preprocessing Sastrawi SOP-aware, 2) Klasifikasi NLP 3 kelas, "
        "3) Logical Parser menghasilkan FlowchartIR JSON, 4) Pre-trained LLM Ollama Llama 3.1 dengan 3x repair & fallback, "
        "5) Graph & Mermaid Validator yang menjamin 7 invarian graf, dan 6) Web UI dengan renderer ortogonal 90 derajat gaya Visio.",
    )

    # =========================================================================
    # SLIDE 3 — DATASET ASLI HUGGING FACE & AKURASI NLP (01:45 - 02:45)
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header(
        s3,
        "2. Data & Model NLP • 01:00",
        "Dataset Asli Hugging Face & Performa Klasifikasi NLP",
        "674 data sekunder publik ASLI dari Hugging Face (tanpa modifikasi) + ablasi klasifikasi 3 kelas Sastrawi.",
        3,
        total_slides,
    )

    # Left column: 3 Real Hugging Face Datasets + Local Supervised
    add_rect(s3, 0.6, 1.66, 6.25, 5.18, fill=C_WHITE, border=C_LIGHT_BORDER, radius=0.06)
    add_textbox(s3, 0.84, 1.82, 5.75, 0.34, "Sumber Data Asli (Hugging Face + Supervised Lokal)", font_size=14, bold=True, color=C_NAVY)

    ds_rows = [
        ("HF • Prosedur Akademik ID", "ghaniashafiqa/Dataset_Prosedur_Akademik", "178 SOP Asli (100% Valid)", C_BLUE),
        ("HF • WikiLingua Indonesia", "ColosseumofRome/wiki_lingua (id.wikihow.com)", "300 / 16.308 (100% Valid)", C_EMERALD),
        ("HF • Mermaid Flowchart", "RonnieAllen/mermaid-flowchart-dataset", "196 Diagram (100% Valid)", C_AMBER),
        ("Lokal • Supervised & Gold", "dataset_sop.csv (100 kalimat) & sop_dataset_mermaid.csv (25 SOP)", "Latih 3 Kelas & Benchmark", C_NAVY),
    ]
    for idx, (tag, name, stat, accent) in enumerate(ds_rows):
        y = 2.30 + idx * 1.08
        add_rect(s3, 0.84, y, 5.76, 0.92, fill=C_BG, border=C_LIGHT_BORDER, radius=0.08)
        add_rect(s3, 0.84, y, 0.12, 0.92, fill=accent, border=None, shape_type=MSO_SHAPE.RECTANGLE)
        add_textbox(s3, 1.08, y + 0.08, 3.2, 0.24, tag, font_size=10, bold=True, color=accent)
        add_textbox(s3, 4.10, y + 0.08, 2.36, 0.26, stat, font_size=10, bold=True, color=C_NAVY, align=PP_ALIGN.RIGHT)
        add_textbox(s3, 1.08, y + 0.38, 5.36, 0.44, name, font_size=11.5, color=C_TEXT)

    # Right column: Ablation bars + Kondisi Recall highlight
    add_rect(s3, 7.1, 1.66, 5.63, 5.18, fill=C_WHITE, border=C_LIGHT_BORDER, radius=0.06)
    add_textbox(s3, 7.34, 1.82, 5.15, 0.34, "Studi Ablasi NLP 3 Kelas (dataset_sop.csv)", font_size=14, bold=True, color=C_NAVY)

    ablation = [
        ("Baseline Sastrawi Default", 0.56, "56.0% CV  |  60.0% Holdout", C_MUTED),
        ("+ SOP-Aware Stopwords", 0.69, "69.0% CV (+13 pts)  |  70.0% Holdout", C_VISIO),
        ("+ Word & Char N-gram + BOS", 0.79, "79.0% CV (+23 pts)  |  80.0% Holdout", C_EMERALD),
    ]
    for idx, (label, val, sub, color) in enumerate(ablation):
        y = 2.34 + idx * 0.94
        add_textbox(s3, 7.34, y, 5.1, 0.26, label, font_size=11.5, bold=True, color=C_NAVY)
        add_rect(s3, 7.34, y + 0.30, 5.05, 0.24, fill=RGBColor(226, 232, 240), border=None, radius=0.35)
        add_rect(s3, 7.34, y + 0.30, 5.05 * val, 0.24, fill=color, border=None, radius=0.35)
        add_textbox(s3, 7.34, y + 0.58, 5.1, 0.24, sub, font_size=10, color=C_MUTED)

    # Big Recall Kondisi KPI card
    add_rect(s3, 7.34, 5.26, 5.10, 1.32, fill=C_EMERALD_SOFT, border=RGBColor(167, 243, 208), radius=0.08)
    add_textbox(s3, 7.52, 5.38, 1.8, 0.72, "97.0%", font_size=34, bold=True, color=C_EMERALD)
    add_textbox(
        s3, 9.38, 5.42, 2.92, 1.05,
        "Recall Kelas 'Kondisi' (32/33)\nTitik percabangan SOP hampir tidak pernah terlewat • Siap plug-and-play IndoBERT.",
        font_size=11, bold=True, color=C_NAVY,
    )

    add_notes(
        s3,
        "[01:45 - 02:45 | 1 menit]\n"
        "Data agen berasal dari 3 dataset sekunder publik asli Hugging Face tanpa modifikasi (total 674 data): "
        "178 SOP Prosedur Akademik Indonesia, 300 panduan WikiLingua Indonesia dari id.wikihow.com, dan 196 diagram Mermaid eksternal — "
        "semuanya mencapai 100% valid.\n"
        "Untuk model klasifikasi 3 kelas pada dataset_sop.csv, menjaga kata kunci logika 'jika/tidak' serta menambah char n-gram "
        "menaikkan akurasi dari 56% menjadi 79% CV (80% holdout) dengan Recall kelas Kondisi 97%.",
    )

    # =========================================================================
    # SLIDE 4 — FOKUS UTAMA: LIVE DEMO PRODUK (02:45 - 08:15 | 5m 30s!)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    set_slide_bg(s4, C_NAVY)
    add_rect(s4, 0, 0, 13.333, 0.10, fill=C_EMERALD, border=None, shape_type=MSO_SHAPE.RECTANGLE)

    pill = add_rect(s4, 0.65, 0.42, 3.6, 0.34, fill=RGBColor(6, 78, 59), border=C_EMERALD, radius=0.45)
    p = pill.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = "3. FOKUS UTAMA • LIVE DEMO (± 5,5 MENIT)"
    r.font.name = FONT
    r.font.size = Pt(10)
    r.font.bold = True
    r.font.color.rgb = RGBColor(167, 243, 208)

    add_textbox(s4, 11.6, 0.42, 1.1, 0.32, f"4 / {total_slides}", font_size=11, bold=True, color=RGBColor(148, 163, 184), align=PP_ALIGN.RIGHT)
    add_textbox(s4, 0.65, 0.88, 12.0, 0.60, "Live Demo Produk NLP Agent", font_size=34, bold=True, color=C_WHITE)
    add_textbox(s4, 0.65, 1.50, 12.0, 0.38, "Web UI Interaktif: http://127.0.0.1:8000/   •   Swagger API: http://127.0.0.1:8000/docs", font_size=14, color=RGBColor(147, 197, 253))

    demo_cards = [
        ("01", "Preset Multi-Kondisi & Loop", "Uji 'SOP Kalibrasi' → Flowchart Visio 90°, jalur loop rapi, toggle cepat Arah TD ↔ LR, & ganti tema.", C_BLUE),
        ("02", "Inspeksi NLP Sastrawi", "Buka tab 'Inspeksi NLP' → Tunjukkan hasil preprocessing Sastrawi SOP-aware, badge 3 kelas & confidence.", C_EMERALD),
        ("03", "Uji Data Asli Hugging Face", "Buka tab 'Dataset HF' → Uji SOP Prosedur Akademik ID & WikiLingua ID asli tanpa modifikasi + catatan Informasi.", C_AMBER),
        ("04", "Live Edit, Ekspor & Error", "Validasi error baris di 'Editor Mermaid', render ulang dari 'IR JSON', ekspor PNG/SVG, & uji EMPTY_SOP_INPUT.", C_VISIO),
        ("05", "Ollama Llama 3.1 & API Docs", "Tunjukkan status hijau Ollama llama3.1 aktif (Hybrid LLM sukses attempt 1) & endpoint REST di Swagger /docs.", C_EMERALD),
    ]

    for idx, (num, title, desc, accent) in enumerate(demo_cards):
        y = 2.15 + idx * 0.96
        add_rect(s4, 0.65, y, 12.03, 0.82, fill=C_NAVY_SOFT, border=RGBColor(51, 65, 85), radius=0.08)
        nb = add_rect(s4, 0.84, y + 0.16, 0.56, 0.50, fill=accent, border=None, radius=0.22)
        p = nb.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = num
        r.font.name = FONT
        r.font.size = Pt(13)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

        add_textbox(s4, 1.56, y + 0.10, 3.25, 0.62, title, font_size=14, bold=True, color=C_WHITE, valign=MSO_ANCHOR.MIDDLE)
        add_textbox(s4, 4.92, y + 0.10, 7.55, 0.62, desc, font_size=12, color=RGBColor(203, 213, 225), valign=MSO_ANCHOR.MIDDLE)

    add_notes(
        s4,
        "[02:45 - 08:15 | 5 menit 30 detik — PINDAH LAYAR KE BROWSER http://127.0.0.1:8000/]\n"
        "1) Status hijau NLP & Ollama -> Preset 'SOP Kalibrasi' -> Konversi -> Visio 90°, jalur loop, toggle Arah TD <-> LR, ganti tema.\n"
        "2) Tab 'Inspeksi NLP' -> tunjukkan kalimat asli, hasil Sastrawi SOP-aware, badge 3 kelas, skor confidence.\n"
        "3) Tab 'Dataset HF' -> uji SOP asli Prosedur Akademik ID (dan 1 contoh WikiLingua ID) -> tunjukkan pemisahan catatan Informasi.\n"
        "4) Tab 'Editor Mermaid' (hapus ']' -> Validasi Sintaks -> Ctrl+Z), Tab 'IR JSON', Ekspor PNG, Bersihkan -> Konversi kosong (EMPTY_SOP_INPUT).\n"
        "5) Tunjukkan Ollama llama3.1 aktif (Mode Hybrid LLM berhasil attempt 1) & intip sebentar Swagger /docs.",
    )

    # =========================================================================
    # SLIDE 5 — RINGKASAN EVALUASI & PENUTUP (08:15 - 09:15)
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header(
        s5,
        "4. Evaluasi & Penutup • 01:00",
        "Ringkasan Hasil Evaluasi & Kesimpulan",
        "Seluruh metrik berasal dari pengujian empiris nyata (699 dokumen & diagram + 77 automated tests).",
        5,
        total_slides,
    )

    kpis = [
        ("100%", "25 / 25 Gold SOP", "Validitas Graf & Mermaid\n(vs 0% mT5-small)", C_EMERALD),
        ("100%", "478 / 478 Data HF", "178 Prosedur Akademik +\n300 WikiLingua (2.065 kal.)", C_BLUE),
        ("70–148 ms", "Latensi CPU", "Mode deterministik cepat;\nHybrid Llama 3.1 sukses #1", C_VISIO_DEEP),
        ("77 / 77", "Pytest Passed", "Unit + Integration Tests\n& 8/8 Skenario Error Wajib", C_NAVY),
    ]
    for idx, (val, label, sub, accent) in enumerate(kpis):
        x = 0.6 + idx * 3.10
        add_rect(s5, x, 1.66, 2.86, 1.72, fill=C_WHITE, border=C_LIGHT_BORDER, radius=0.07)
        add_rect(s5, x, 1.66, 2.86, 0.08, fill=accent, border=None, shape_type=MSO_SHAPE.RECTANGLE)
        add_textbox(s5, x + 0.14, 1.82, 2.58, 0.56, val, font_size=28, bold=True, color=accent, align=PP_ALIGN.CENTER)
        add_textbox(s5, x + 0.14, 2.40, 2.58, 0.30, label, font_size=12, bold=True, color=C_NAVY, align=PP_ALIGN.CENTER)
        add_textbox(s5, x + 0.14, 2.74, 2.58, 0.56, sub, font_size=10, color=C_MUTED, align=PP_ALIGN.CENTER)

    # Concise Kesimpulan & Future Work cards
    add_rect(s5, 0.6, 3.62, 5.9, 1.75, fill=C_WHITE, border=C_LIGHT_BORDER, radius=0.06)
    add_textbox(s5, 0.84, 3.76, 5.4, 0.32, "Kesimpulan Utama", font_size=14, bold=True, color=C_EMERALD)
    add_textbox(
        s5, 0.84, 4.12, 5.42, 1.15,
        "• Produk NLP Agent SOP-to-Flowchart Transpiler berjalan end-to-end dengan validitas 100% pada benchmark lokal maupun 674 data asli Hugging Face.\n"
        "• Terintegrasi penuh dengan Ollama Llama 3.1, fallback deterministik, & visualisasi Visio ortogonal 90°.",
        font_size=11.5, color=C_TEXT,
    )

    add_rect(s5, 6.83, 3.62, 5.9, 1.75, fill=C_WHITE, border=C_LIGHT_BORDER, radius=0.06)
    add_textbox(s5, 7.07, 3.76, 5.4, 0.32, "Pengembangan Lanjutan", font_size=14, bold=True, color=C_AMBER)
    add_textbox(
        s5, 7.07, 4.12, 5.42, 1.15,
        "• Menambah sampel berlabel kelas 'Informasi' & menjalankan fine-tuning pre-trained IndoBERT pada GPU.\n"
        "• Menambahkan dukungan swimlane aktor BPMN & ekspor dokumen SOP terintegrasi.",
        font_size=11.5, color=C_TEXT,
    )

    # Closing banner
    add_rect(s5, 0.6, 5.62, 12.13, 1.25, fill=C_NAVY, border=None, radius=0.08)
    add_textbox(s5, 0.9, 5.76, 8.2, 0.48, "Terima Kasih — Siap untuk Tanya Jawab", font_size=22, bold=True, color=C_WHITE)
    add_textbox(
        s5, 0.9, 6.26, 8.5, 0.40,
        "SOP-to-Flowchart Transpiler • Asesmen CPMK0503 (UAS) • Web UI: http://127.0.0.1:8000/",
        font_size=11.5, color=RGBColor(147, 197, 253),
    )
    add_textbox(
        s5, 9.5, 5.94, 2.95, 0.58,
        "[Nama Anda]\nNIM: [NIM Anda]",
        font_size=12, bold=True, color=RGBColor(226, 232, 240), align=PP_ALIGN.RIGHT,
    )

    add_notes(
        s5,
        "[08:15 - 09:15 | 1 menit]\n"
        "Sebagai rangkuman evaluasi: 100% valid pada 25 gold benchmark (dibanding mT5-small 0%), 100% valid pada 478 SOP & panduan asli Hugging Face "
        "(2.065 kalimat nyata) plus 196/196 diagram Mermaid, rata-rata 70-148 ms di CPU, Mode Hybrid Llama 3.1 sukses di percobaan pertama, "
        "dan 77/77 pengujian pytest lulus termasuk 8 skenario error.\n"
        "Ke depannya, penambahan data kelas Informasi dan fine-tuning IndoBERT di GPU akan makin memperkuat agen ini.\n"
        "Demikian presentasi dan demo dari saya. Terima kasih. Wassalamu'alaikum warahmatullahi wabarakatuh.",
    )

    OUTPUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUTPUT_PPTX))
    return OUTPUT_PPTX


if __name__ == "__main__":
    out = build_presentation()
    print(f"PPTX 5-slide berhasil dibuat: {out} ({out.stat().st_size:,} bytes)")
