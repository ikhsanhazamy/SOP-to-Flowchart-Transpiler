"""SOP input validation and Indonesian sentence/step segmentation."""

from __future__ import annotations

import re

from app.core.exceptions import EmptySOPInputError, InvalidSOPInputError

# Common Indonesian abbreviations whose trailing period should not split sentences.
_ABBREVIATIONS = (
    "no",
    "dr",
    "drs",
    "ir",
    "prof",
    "rp",
    "dll",
    "dst",
    "dsb",
    "yth",
    "dlm",
    "tgl",
    "hal",
    "pt",
    "cv",
    "ud",
    "tbk",
    "s.d",
    "a.n",
    "u.p",
    "c.q",
)

_ABBREV_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(a) for a in _ABBREVIATIONS) + r")\.",
    flags=re.IGNORECASE,
)

# Leading list / step numbering markers: "1.", "1)", "a.", "(1)", "Langkah 1:", "-", "*", "•"
_LEADING_MARKER_PATTERN = re.compile(
    r"^\s*(?:"
    r"(?:langkah|tahap|prosedur|bagian)\s+\d+\s*[:.\-)]?\s*|"
    r"\(?\d+[.)]\s+|"
    r"\(?[a-zA-Z][.)]\s+|"
    r"[-*•▪◦]+\s+"
    r")",
    flags=re.IGNORECASE,
)

# Decimal numbers like 25.5 or 3.14
_DECIMAL_PATTERN = re.compile(r"(\d)\.(\d)")

# Sentence boundary split on '.', '!', '?', or ';' followed by whitespace
_SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[.!?;])\s+")

_ALPHA_PATTERN = re.compile(r"[A-Za-zÀ-ÿ]")


def validate_sop_text(
    text: str | None,
    *,
    min_chars: int = 5,
    max_chars: int = 20000,
) -> str:
    """Validate raw SOP input text and return normalized stripped text.

    Raises:
        EmptySOPInputError: If input is None, empty, or whitespace-only.
        InvalidSOPInputError: If input is non-string, too short/long, or has no words.
    """
    if text is None or not isinstance(text, str):
        raise InvalidSOPInputError("Teks SOP harus berupa string yang valid.")

    cleaned = text.strip()
    if not cleaned:
        raise EmptySOPInputError("Teks SOP tidak boleh kosong.")

    if len(cleaned) < min_chars:
        raise InvalidSOPInputError(
            f"Teks SOP terlalu pendek (minimal {min_chars} karakter).",
            details={"length": len(cleaned), "min_chars": min_chars},
        )

    if len(cleaned) > max_chars:
        raise InvalidSOPInputError(
            f"Teks SOP melebihi batas maksimum {max_chars} karakter.",
            details={"length": len(cleaned), "max_chars": max_chars},
        )

    if not _ALPHA_PATTERN.search(cleaned):
        raise InvalidSOPInputError(
            "Teks SOP tidak valid karena tidak mengandung kata/huruf yang bermakna.",
        )

    return cleaned


def _strip_leading_marker(line: str) -> str:
    """Remove numbering or bullet markers from the beginning of a line."""
    prev = None
    curr = line.strip()
    while curr != prev:
        prev = curr
        curr = _LEADING_MARKER_PATTERN.sub("", curr).strip()
    return curr


def split_sop_sentences(
    text: str,
    *,
    min_chars: int = 5,
    max_chars: int = 20000,
) -> list[str]:
    """Split an Indonesian SOP text into clean individual sentences/steps.

    Supports numbered lists, bulleted lists, multi-line procedures, and multi-sentence
    paragraphs while protecting Indonesian abbreviations and decimal numbers.
    """
    validated = validate_sop_text(text, min_chars=min_chars, max_chars=max_chars)

    sentences: list[str] = []
    # Normalize line endings and split line by line first (common in Indonesian SOPs)
    raw_lines = [line.strip() for line in validated.replace("\r\n", "\n").split("\n")]

    for line in raw_lines:
        if not line:
            continue

        stripped_line = _strip_leading_marker(line)
        if not stripped_line:
            continue

        # Protect abbreviations and decimals before splitting on punctuation
        protected = _DECIMAL_PATTERN.sub(r"\1<DOT>\2", stripped_line)
        protected = _ABBREV_PATTERN.sub(r"\1<DOT>", protected)

        parts = _SENTENCE_SPLIT_PATTERN.split(protected)
        for part in parts:
            restored = part.replace("<DOT>", ".").strip()
            restored = _strip_leading_marker(restored)
            # Collapse internal excessive whitespace
            restored = re.sub(r"\s+", " ", restored).strip()
            if restored and _ALPHA_PATTERN.search(restored):
                sentences.append(restored)

    if not sentences:
        raise InvalidSOPInputError(
            "Tidak ditemukan kalimat SOP yang valid setelah segmentasi teks."
        )

    return sentences
