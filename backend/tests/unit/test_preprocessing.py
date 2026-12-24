"""Unit tests for Indonesian SOP text splitting and Sastrawi preprocessing."""

from __future__ import annotations

import pytest

from app.core.exceptions import EmptySOPInputError, InvalidSOPInputError
from app.preprocessing.cleaner import IndonesianTextPreprocessor
from app.preprocessing.splitter import split_sop_sentences, validate_sop_text


class TestSOPValidationAndSplitting:
    def test_empty_input_raises_empty_error(self) -> None:
        with pytest.raises(EmptySOPInputError) as exc_info:
            validate_sop_text("   \n\t  ")
        assert exc_info.value.error_code == "EMPTY_SOP_INPUT"
        assert exc_info.value.status_code == 422

    def test_too_short_input_raises_invalid_error(self) -> None:
        with pytest.raises(InvalidSOPInputError) as exc_info:
            validate_sop_text("Hai")
        assert exc_info.value.error_code == "INVALID_SOP_INPUT"

    def test_non_alphabetic_input_raises_invalid_error(self) -> None:
        with pytest.raises(InvalidSOPInputError):
            validate_sop_text("1234567890 !!! ???")

    def test_exceeds_max_length_raises_invalid_error(self) -> None:
        with pytest.raises(InvalidSOPInputError):
            validate_sop_text("a" * 101, max_chars=100)

    def test_splits_numbered_and_bulleted_sop(self) -> None:
        sop = """
        1. Siapkan mortir dan stamper yang bersih.
        2. Jika berat serbuk belum mencapai 50.5 gram, tambahkan bahan pengisi.
        - Pastikan suhu ruangan tetap stabil di 25 derajat celcius.
        Langkah 3: Masukkan campuran ke dalam kertas perkamen.
        """
        sentences = split_sop_sentences(sop)
        assert len(sentences) == 4
        assert sentences[0] == "Siapkan mortir dan stamper yang bersih."
        assert "50.5 gram" in sentences[1]
        assert sentences[2].startswith("Pastikan suhu ruangan")
        assert sentences[3] == "Masukkan campuran ke dalam kertas perkamen."

    def test_preserves_indonesian_abbreviations(self) -> None:
        sop = "Hubungi dr. Budi di PT. Nusantara No. 5 segera. Catat hasil pemeriksaan."
        sentences = split_sop_sentences(sop)
        assert len(sentences) == 2
        assert "dr. Budi" in sentences[0]
        assert "PT. Nusantara" in sentences[0]
        assert "No. 5" in sentences[0]


@pytest.fixture(scope="module")
def preprocessor() -> IndonesianTextPreprocessor:
    return IndonesianTextPreprocessor(preserve_logic_words=True)


class TestIndonesianPreprocessor:
    def test_case_folding_and_punctuation_removal(
        self, preprocessor: IndonesianTextPreprocessor
    ) -> None:
        result = preprocessor.preprocess_detailed(
            "Timbang bahan aktif (50 gram) sesuai resep!"
        )
        assert result.case_folded == "timbang bahan aktif (50 gram) sesuai resep!"
        assert "(" not in result.punctuation_removed
        assert "!" not in result.punctuation_removed
        assert "50" not in result.punctuation_removed

    def test_preserves_conditional_logic_words(
        self, preprocessor: IndonesianTextPreprocessor
    ) -> None:
        processed = preprocessor.preprocess(
            "Jika dokumen belum lengkap, kembalikan formulir kepada pemohon."
        )
        tokens = set(processed.split())
        assert "jika" in tokens
        assert "belum" in tokens
        # Stemmed forms from Sastrawi
        assert "kembali" in tokens or "kembalikan" in tokens

    def test_stemming_reduces_inflected_indonesian_verbs(
        self, preprocessor: IndonesianTextPreprocessor
    ) -> None:
        processed = preprocessor.preprocess(
            "Membersihkan peralatan dan menyimpan bahan baku."
        )
        tokens = set(processed.split())
        assert "bersih" in tokens
        assert "simpan" in tokens
