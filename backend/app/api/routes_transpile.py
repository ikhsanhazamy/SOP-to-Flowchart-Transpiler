"""End-to-end Transpile, Mermaid rendering/validation, and preset SOP example routes."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas.mermaid import (
    MermaidValidationReport,
    RenderFromIRRequest,
    RenderFromIRResponse,
    SOPExamplePreset,
    TranspileRequest,
    TranspileResponse,
    ValidateMermaidRequest,
)

router = APIRouter(prefix="/api/v1", tags=["Transpiler & Mermaid"])

SOP_EXAMPLE_PRESETS: list[SOPExamplePreset] = [
    SOPExamplePreset(
        id="kalibrasi_timbangan",
        title="SOP Kalibrasi & Penimbangan Serbuk",
        category="Laboratorium (Loop + Multi-Kondisi)",
        description="Contoh SOP dengan 2 titik keputusan dan loop kalibrasi/penyesuaian ulang.",
        text=(
            "Nyalakan timbangan digital. "
            "Periksa apakah angka menunjukkan nol. "
            "Jika tidak, lakukan kalibrasi. "
            "Jika ya, letakkan wadah. "
            "Masukkan serbuk sesuai berat yang ditentukan. "
            "Periksa berat serbuk. "
            "Jika sesuai, proses selesai. "
            "Jika tidak, lakukan penyesuaian dan periksa kembali."
        ),
    ),
    SOPExamplePreset(
        id="verifikasi_dokumen",
        title="SOP Verifikasi Kelengkapan Dokumen",
        category="Administrasi (Percabangan + Loop)",
        description="Alur pemeriksaan dokumen pemohon beserta informasi kebijakan layanan.",
        text=(
            "Layanan verifikasi dokumen beroperasi pukul 08.00 hingga 16.00 WIB. "
            "Petugas menerima berkas permohonan dari pemohon. "
            "Periksa kelengkapan dokumen persyaratan. "
            "Jika dokumen tidak lengkap, minta pemohon melengkapi dokumen lalu periksa kembali. "
            "Jika dokumen lengkap, lakukan verifikasi identitas pemohon. "
            "Catat data ke sistem registrasi dan terbitkan tanda terima."
        ),
    ),
    SOPExamplePreset(
        id="login_aplikasi",
        title="SOP Autentikasi Pengguna Aplikasi",
        category="Sistem Informasi (Validasi Kredensial)",
        description="Alur masuk aplikasi dengan validasi akun dan pengulangan input.",
        text=(
            "Buka aplikasi portal layanan. "
            "Masukkan nama pengguna dan kata sandi. "
            "Sistem memeriksa validitas kredensial. "
            "Jika kredensial benar, tampilkan halaman utama. "
            "Jika salah, tampilkan pesan kesalahan dan minta pengguna memasukkan ulang kredensial."
        ),
    ),
    SOPExamplePreset(
        id="inspeksi_kemasan",
        title="SOP Inspeksi Kualitas Kemasan Produk",
        category="Quality Control (Cabang Paralel)",
        description="Dua jalur pemrosesan berbeda yang bermuara ke akhir proses.",
        text=(
            "Semua produk wajib melalui inspeksi sebelum dikirim ke gudang. "
            "Periksa kondisi fisik kemasan produk. "
            "Jika kemasan rusak, pisahkan produk untuk pemeriksaan lanjutan. "
            "Jika kemasan baik, lakukan pelabelan dan simpan produk di rak siap kirim."
        ),
    ),
    SOPExamplePreset(
        id="pengajuan_cuti",
        title="SOP Pengajuan Cuti Karyawan",
        category="HRD (Approval + Catatan Informasi)",
        description="SOP bisnis umum yang memadukan Tindakan, Kondisi, dan Informasi.",
        text=(
            "Pengajuan cuti tahunan diajukan minimal 3 hari kerja sebelum tanggal cuti. "
            "Karyawan mengisi formulir pengajuan cuti pada portal HRIS. "
            "Atasan langsung meninjau jadwal dan permohonan cuti. "
            "Jika atasan menyetujui, HRD mencatat cuti dan mengirim notifikasi persetujuan. "
            "Jika atasan menolak, sistem mengirim alasan penolakan kepada karyawan."
        ),
    ),
]


@router.post("/transpile", response_model=TranspileResponse)
def transpile_sop(
    payload: TranspileRequest,
    request: Request,
) -> TranspileResponse:
    """Run full pipeline: SOP text -> NLP -> Logical Parser -> LLM -> Validator -> Mermaid."""
    service = request.app.state.transpiler_service
    return service.transpile(payload)


@router.post("/mermaid/render-from-ir", response_model=RenderFromIRResponse)
def render_mermaid_from_ir(
    payload: RenderFromIRRequest,
    request: Request,
) -> RenderFromIRResponse:
    """Validate an edited FlowchartIR JSON and render Mermaid.js code without calling LLM."""
    service = request.app.state.transpiler_service
    return service.render_from_ir(
        payload.flowchart_ir,
        direction=payload.direction,
    )


@router.post("/mermaid/validate", response_model=MermaidValidationReport)
def validate_mermaid_code(
    payload: ValidateMermaidRequest,
    request: Request,
) -> MermaidValidationReport:
    """Validate user-edited Mermaid flowchart syntax."""
    validator = request.app.state.mermaid_validator
    return validator.validate(payload.mermaid_code)


@router.get("/examples", response_model=list[SOPExamplePreset])
def list_sop_examples() -> list[SOPExamplePreset]:
    """Return curated Indonesian SOP examples for the web editor and demo."""
    return SOP_EXAMPLE_PRESETS
