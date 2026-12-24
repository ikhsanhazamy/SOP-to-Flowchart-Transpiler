"""Linguistic rules for parsing classified Indonesian SOP sentences."""

from __future__ import annotations

import re

from app.schemas.flowchart_ir import ParsedClause
from app.schemas.nlp import SentenceClassification

# Conditional prefix markers in Indonesian SOPs
_COND_PREFIX_RE = re.compile(
    r"^(?:jika|apabila|bila|kalau|jikalau|seandainya|andaikan)\s+(.+)$",
    flags=re.IGNORECASE,
)

# Trailing conditional markers: "Hubungi teknisi bila masalah masih berlanjut."
_COND_INLINE_RE = re.compile(
    r"^(.+?)\s+(jika|apabila|bila|kalau)\s+(.+)$",
    flags=re.IGNORECASE,
)

# Verification / inspection actions that often precede a "Jika ya / Jika tidak" decision
_CHECK_ACTION_RE = re.compile(
    r"^(?:periksa|cek|pastikan|verifikasi|cocokkan|uji|validasi|evaluasi)\b",
    flags=re.IGNORECASE,
)

# Explicit loop-back cues
_LOOP_BACK_RE = re.compile(
    r"\b(?:"
    r"periksa\s+kembali|cek\s+kembali|ulangi|ulang\s+proses|"
    r"kembali\s+ke|memasukkan\s+ulang|masukkan\s+ulang|"
    r"inspeksi\s+ulang|verifikasi\s+ulang|periksa\s+ulang|"
    r"lakukan\s+ulang|kirim\s+ulang"
    r")\b",
    flags=re.IGNORECASE,
)

# Explicit terminal / stop cues
_TERMINAL_RE = re.compile(
    r"\b(?:"
    r"proses\s+selesai|akhiri\s+proses|hentikan\s+proses|"
    r"tutup\s+inspeksi|selesai\s+dilakukan"
    r")\b",
    flags=re.IGNORECASE,
)

# Pure terminal action (the entire consequent just means go to End)
_PURE_TERMINAL_ACTION_RE = re.compile(
    r"^(?:proses\s+selesai|akhiri\s+proses|selesai|hentikan\s+proses|tutup\s+proses)\.?$",
    flags=re.IGNORECASE,
)

# Short polarity conditions directly referencing the preceding check
_SHORT_POSITIVE_CONDITIONS = frozenset(
    {
        "ya",
        "iya",
        "benar",
        "sesuai",
        "lengkap",
        "normal",
        "berhasil",
        "valid",
        "baik",
        "cukup",
        "tersedia",
        "ditemukan",
        "aktif",
        "didukung",
        "bersih",
        "homogen",
        "sudah sesuai",
        "sudah benar",
        "sudah lengkap",
        "sudah homogen",
        "sudah bersih",
    }
)

_SHORT_NEGATIVE_CONDITIONS = frozenset(
    {
        "tidak",
        "bukan",
        "salah",
        "gagal",
        "rusak",
        "belum",
        "tidak sesuai",
        "belum sesuai",
        "tidak benar",
        "belum benar",
        "tidak lengkap",
        "belum lengkap",
        "tidak normal",
        "tidak valid",
        "tidak cukup",
        "tidak tersedia",
        "tidak ditemukan",
        "tidak aktif",
        "tidak didukung",
        "belum bersih",
        "belum homogen",
        "bermasalah",
    }
)

# Explicit syntactic negation tokens inside a condition clause
_SYNTACTIC_NEGATION_RE = re.compile(
    r"\b(?:tidak|belum|bukan|tanpa|di\s+luar)\b",
    flags=re.IGNORECASE,
)

# Inherently negative predicate words (when NOT preceded by syntactic negation)
_NEGATIVE_PREDICATE_RE = re.compile(
    r"\b(?:gagal|salah|rusak|kurang|error|kesalahan|ketidaksesuaian|bermasalah|"
    r"menolak|ditolak|tolak|habis|kosong|kedaluwarsa|kadaluarsa|tunggakan)\b",
    flags=re.IGNORECASE,
)


def _is_negated_condition(cond_lower: str) -> bool:
    """Evaluate polarity of an Indonesian condition clause, handling double negations.

    Examples:
        "perangkat rusak" -> True (negative state)
        "perangkat tidak rusak" -> False (double negation -> positive state)
        "dokumen tidak lengkap" -> True (negated positive state)
        "tidak ditemukan ketidaksesuaian" -> False (double negation -> positive state)
    """
    has_syntactic_neg = bool(_SYNTACTIC_NEGATION_RE.search(cond_lower))
    has_negative_pred = bool(_NEGATIVE_PREDICATE_RE.search(cond_lower))
    # XOR: syntactic negation flips the polarity of a negative predicate
    return has_syntactic_neg ^ has_negative_pred

# Antonym pairs used to detect when two consecutive conditions represent opposite branches
_ANTONYM_PAIRS: tuple[tuple[str, str], ...] = (
    ("berhasil", "gagal"),
    ("benar", "salah"),
    ("baik", "rusak"),
    ("normal", "rusak"),
    ("menyetujui", "menolak"),
    ("disetujui", "ditolak"),
    ("setuju", "tolak"),
    ("menerima", "menolak"),
    ("diterima", "ditolak"),
    ("lulus", "gagal"),
    ("tersedia", "habis"),
    ("cukup", "kurang"),
    ("lengkap", "belum lengkap"),
    ("sesuai", "belum sesuai"),
    ("homogen", "belum homogen"),
    ("bersih", "belum bersih"),
    ("aktif", "nonaktif"),
    ("dalam rentang", "di luar rentang"),
)

_STOP_TOPIC_WORDS = frozenset(
    {
        "tidak",
        "belum",
        "bukan",
        "sudah",
        "telah",
        "masih",
        "ada",
        "terjadi",
        "ditemukan",
        "berada",
        "dalam",
        "di",
        "luar",
        "yang",
        "dan",
        "atau",
        "adalah",
        "apakah",
        "jika",
        "apabila",
        "bila",
        "kalau",
    }
)


def _clean_phrase(text: str) -> str:
    """Trim whitespace and redundant trailing punctuation."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    cleaned = cleaned.rstrip(".;,")
    return cleaned.strip()


def _capitalize_first(text: str) -> str:
    if not text:
        return text
    return text[0].upper() + text[1:]


def extract_condition_and_action(raw_text: str) -> tuple[str | None, str | None]:
    """Extract (condition_clause, consequent_action) from a conditional Indonesian sentence."""
    stripped = _clean_phrase(raw_text)

    prefix_match = _COND_PREFIX_RE.match(stripped)
    if prefix_match:
        remainder = prefix_match.group(1).strip()
        # Standard Indonesian comma or "maka" separator: "Jika X, Y" or "Jika X maka Y"
        if "," in remainder:
            cond_part, action_part = remainder.split(",", 1)
            action_part = re.sub(r"^\s*maka\s+", "", action_part, flags=re.IGNORECASE)
            return _clean_phrase(cond_part), _clean_phrase(action_part)

        maka_split = re.split(r"\bmaka\b", remainder, maxsplit=1, flags=re.IGNORECASE)
        if len(maka_split) == 2:
            return _clean_phrase(maka_split[0]), _clean_phrase(maka_split[1])

        # Fallback: "berarti" separator (e.g. "Jika lampu berkedip merah berarti baterai lemah")
        berarti_split = re.split(r"\bberarti\b", remainder, maxsplit=1, flags=re.IGNORECASE)
        if len(berarti_split) == 2:
            return _clean_phrase(berarti_split[0]), _clean_phrase(berarti_split[1])

        return _clean_phrase(remainder), None

    # Inline trailing condition: "Hubungi tim dukungan teknis bila masalah masih berlanjut."
    inline_match = _COND_INLINE_RE.match(stripped)
    if inline_match:
        action_part = _clean_phrase(inline_match.group(1))
        cond_part = _clean_phrase(inline_match.group(3))
        if action_part and cond_part:
            return cond_part, action_part

    return None, None


def is_pure_terminal_action(action_text: str | None) -> bool:
    """Return True if the consequent action purely signifies ending the workflow."""
    if not action_text:
        return False
    return bool(_PURE_TERMINAL_ACTION_RE.match(action_text.strip()))


def format_decision_question(condition_text: str) -> str:
    """Format a condition clause as a clean Indonesian decision question ending with '?'."""
    cleaned = _clean_phrase(condition_text)
    cleaned = re.sub(r"^(?:apakah|jika|apabila|bila|kalau)\s+", "", cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.rstrip("?").strip()
    if not cleaned:
        return "Kondisi terpenuhi?"
    return f"{_capitalize_first(cleaned)}?"


def derive_question_from_check(check_text: str) -> str:
    """Derive a decision label from a preceding verification step.

    Examples:
        "Periksa apakah angka menunjukkan nol." -> "Angka menunjukkan nol?"
        "Periksa berat serbuk." -> "Berat serbuk sesuai?"
        "Pastikan alat bersih." -> "Alat bersih?"
    """
    cleaned = _clean_phrase(check_text)
    apakah_match = re.search(r"\bapakah\s+(.+)$", cleaned, flags=re.IGNORECASE)
    if apakah_match:
        return format_decision_question(apakah_match.group(1))

    pastikan_match = re.match(r"^pastikan\s+(.+)$", cleaned, flags=re.IGNORECASE)
    if pastikan_match:
        return format_decision_question(pastikan_match.group(1))

    verb_match = re.match(
        r"^(?:periksa|cek|verifikasi|cocokkan|uji|validasi)\s+(.+)$",
        cleaned,
        flags=re.IGNORECASE,
    )
    if verb_match:
        subject = _clean_phrase(verb_match.group(1))
        if subject:
            return format_decision_question(f"{subject} sesuai")

    return format_decision_question(cleaned)


def _condition_topic_tokens(condition_text: str) -> set[str]:
    """Extract normalized topic tokens ignoring polarity/negation words."""
    lowered = condition_text.lower()
    lowered = re.sub(r"[^a-z\s]", " ", lowered)
    tokens = set(lowered.split()) - _STOP_TOPIC_WORDS
    # Strip antonym polarity tokens so "hasil pengujian gagal" and "hasil pengujian berhasil" share topic
    antonym_words = {w for pair in _ANTONYM_PAIRS for phrase in pair for w in phrase.split()}
    return tokens - antonym_words


def are_complementary_conditions(first: ParsedClause, second: ParsedClause) -> bool:
    """Determine whether two consecutive conditional clauses belong to the same decision."""
    if first.step_type != "conditional_branch" or second.step_type != "conditional_branch":
        return False

    c1 = (first.condition_text or "").lower().strip()
    c2 = (second.condition_text or "").lower().strip()
    if not c1 or not c2:
        return False

    # Case 1: Both are short polarities of opposite signs (e.g., "tidak" & "ya", "salah" & "benar")
    if first.is_short_polarity and second.is_short_polarity:
        return first.is_negated_condition != second.is_negated_condition

    # Case 2: One clause explicitly negates the other with syntactic negation (e.g. "X" vs "tidak X")
    has_syn_1 = bool(_SYNTACTIC_NEGATION_RE.search(c1))
    has_syn_2 = bool(_SYNTACTIC_NEGATION_RE.search(c2))
    if has_syn_1 != has_syn_2:
        t1 = _condition_topic_tokens(c1)
        t2 = _condition_topic_tokens(c2)
        if t1 and t2 and len(t1 & t2) >= 1:
            return True

    # Case 3: Opposite polarity (one negated, one positive) with shared topic or short second clause
    if first.is_negated_condition != second.is_negated_condition:
        if first.is_short_polarity or second.is_short_polarity:
            return True

        t1 = _condition_topic_tokens(c1)
        t2 = _condition_topic_tokens(c2)
        if t1 and t2 and len(t1 & t2) >= 1:
            return True

    # Case 4: Explicit antonym pair across the two conditions (e.g., "berhasil" vs "gagal")
    for pos, neg in _ANTONYM_PAIRS:
        if (pos in c1 and neg in c2) or (neg in c1 and pos in c2):
            t1 = _condition_topic_tokens(c1)
            t2 = _condition_topic_tokens(c2)
            if not t1 or not t2 or len(t1 & t2) >= 1:
                return True

    return False


def parse_classified_sentence(item: SentenceClassification) -> ParsedClause:
    """Parse a single NLP-classified sentence into a structured ParsedClause."""
    raw = item.raw_text.strip()
    label = item.label

    # Information sentences are preserved as structured metadata
    if label == "Informasi":
        return ParsedClause(
            sentence_id=item.sentence_id,
            raw_text=raw,
            nlp_label=label,
            step_type="information",
            action_text=_clean_phrase(raw),
        )

    cond_text, action_text = extract_condition_and_action(raw)
    has_explicit_condition = cond_text is not None

    # Treat as conditional if NLP labeled it Kondisi OR it clearly begins with a conditional marker
    if label == "Kondisi" or (has_explicit_condition and _COND_PREFIX_RE.match(raw)):
        eff_cond = cond_text or _clean_phrase(raw)
        eff_action = action_text
        cond_lower = eff_cond.lower().strip()

        is_short_pos = cond_lower in _SHORT_POSITIVE_CONDITIONS
        is_short_neg = cond_lower in _SHORT_NEGATIVE_CONDITIONS
        is_short = is_short_pos or is_short_neg
        is_negated = is_short_neg or (
            not is_short_pos and _is_negated_condition(cond_lower)
        )

        branch_label = "Tidak" if is_negated else "Ya"
        loops_back = bool(_LOOP_BACK_RE.search(eff_action or raw))
        terminates = bool(_TERMINAL_RE.search(eff_action or raw))

        return ParsedClause(
            sentence_id=item.sentence_id,
            raw_text=raw,
            nlp_label=label,
            step_type="conditional_branch",
            condition_text=eff_cond,
            branch_label=branch_label,
            action_text=eff_action,
            is_negated_condition=is_negated,
            is_short_polarity=is_short,
            loops_back=loops_back,
            terminates_process=terminates,
        )

    # Otherwise, it's an Action or Check step (Tindakan)
    cleaned_action = _clean_phrase(raw)
    is_check = bool(_CHECK_ACTION_RE.match(cleaned_action))
    loops_back = bool(_LOOP_BACK_RE.search(cleaned_action))
    terminates = bool(_TERMINAL_RE.search(cleaned_action))

    return ParsedClause(
        sentence_id=item.sentence_id,
        raw_text=raw,
        nlp_label=label,
        step_type="check" if is_check else "action",
        action_text=_capitalize_first(cleaned_action),
        loops_back=loops_back,
        terminates_process=terminates,
    )
