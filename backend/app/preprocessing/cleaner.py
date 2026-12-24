"""Indonesian NLP preprocessing pipeline using Sastrawi."""

from __future__ import annotations

import re
from dataclasses import dataclass

from Sastrawi.Stemmer.StemmerFactory import StemmerFactory
from Sastrawi.StopWordRemover.StopWordRemoverFactory import StopWordRemoverFactory

# Words carrying conditional, temporal, negation, or normative SOP semantics.
# Default Indonesian stopword lists often remove words such as "jika", "apabila",
# "tidak", "belum", "harus", which are critical discriminators between
# Kondisi, Tindakan, and Informasi.
SOP_LOGIC_KEEPWORDS: frozenset[str] = frozenset(
    {
        "jika",
        "apabila",
        "bila",
        "kalau",
        "jikalau",
        "andaikan",
        "seandainya",
        "kecuali",
        "tidak",
        "bukan",
        "belum",
        "tanpa",
        "jangan",
        "harus",
        "wajib",
        "perlu",
        "boleh",
        "dapat",
        "bisa",
        "akan",
        "sudah",
        "telah",
        "masih",
        "sedang",
        "sebelum",
        "setelah",
        "sesudah",
        "hingga",
        "sampai",
        "selama",
        "atau",
        "segera",
        "kembali",
        "ulang",
        "ulangi",
        "maksimal",
        "minimal",
        "adalah",
        "merupakan",
        "bertujuan",
    }
)

_PUNCT_AND_SYMBOLS_PATTERN = re.compile(r"[^a-z\s]")
_WHITESPACE_PATTERN = re.compile(r"\s+")


@dataclass(frozen=True)
class PreprocessingStepsResult:
    """Intermediate artifacts of each preprocessing stage for inspection/audit."""

    original: str
    case_folded: str
    punctuation_removed: str
    stopwords_removed: str
    stemmed: str


class IndonesianTextPreprocessor:
    """Implements Indonesian SOP text preprocessing:

    1. Case folding
    2. Punctuation removal
    3. Stopword removal (Sastrawi, with optional SOP logic cue protection)
    4. Stemming (Sastrawi Nazief-Adriani stemmer with token memoization)
    """

    def __init__(self, *, preserve_logic_words: bool = True) -> None:
        self.preserve_logic_words = preserve_logic_words

        stopword_factory = StopWordRemoverFactory()
        base_stopwords = set(stopword_factory.get_stop_words())
        if preserve_logic_words:
            self._stopwords: frozenset[str] = frozenset(
                base_stopwords - SOP_LOGIC_KEEPWORDS
            )
        else:
            self._stopwords = frozenset(base_stopwords)

        stemmer_factory = StemmerFactory()
        self._stemmer = stemmer_factory.create_stemmer()
        self._stem_cache: dict[str, str] = {}

    def case_fold(self, text: str) -> str:
        """Convert text to lowercase."""
        return text.lower()

    def remove_punctuation(self, text: str) -> str:
        """Remove punctuation, digits, and non-alphabetic symbols."""
        cleaned = _PUNCT_AND_SYMBOLS_PATTERN.sub(" ", text)
        return _WHITESPACE_PATTERN.sub(" ", cleaned).strip()

    def remove_stopwords(self, text: str) -> str:
        """Filter Indonesian stopwords while optionally preserving SOP logic cues."""
        tokens = text.split()
        kept = [tok for tok in tokens if tok not in self._stopwords]
        return " ".join(kept)

    def _stem_token(self, token: str) -> str:
        cached = self._stem_cache.get(token)
        if cached is not None:
            return cached
        stemmed = self._stemmer.stem(token)
        self._stem_cache[token] = stemmed
        return stemmed

    def stem(self, text: str) -> str:
        """Apply Indonesian stemming using Sastrawi with per-token caching."""
        if not text:
            return ""
        tokens = text.split()
        return " ".join(self._stem_token(tok) for tok in tokens)

    def preprocess_detailed(self, text: str) -> PreprocessingStepsResult:
        """Run full preprocessing pipeline and return every intermediate stage."""
        case_folded = self.case_fold(text)
        punctuation_removed = self.remove_punctuation(case_folded)
        stopwords_removed = self.remove_stopwords(punctuation_removed)
        stemmed = self.stem(stopwords_removed)
        return PreprocessingStepsResult(
            original=text,
            case_folded=case_folded,
            punctuation_removed=punctuation_removed,
            stopwords_removed=stopwords_removed,
            stemmed=stemmed,
        )

    def preprocess(self, text: str) -> str:
        """Run full preprocessing pipeline and return final stemmed string."""
        return self.preprocess_detailed(text).stemmed

    def preprocess_batch(self, texts: list[str]) -> list[str]:
        """Preprocess a list of texts."""
        return [self.preprocess(t) for t in texts]
