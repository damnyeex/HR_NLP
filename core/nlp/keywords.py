"""TF-IDF keyword extraction with a dependency-free fallback."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

STOPWORDS_PATH = Path(__file__).resolve().parents[2] / "resources" / "stopwords_ru.txt"
TOKEN_RE = re.compile(r"(?u)\b[А-Яа-яЁёA-Za-z][А-Яа-яЁёA-Za-z0-9+#.-]{2,}\b")
EXTRA_STOPWORDS = {
    "который", "которые", "работа", "работы", "компания", "год", "года",
    "лет", "руб", "рублей", "контакт", "телефон", "почта", "резюме",
    "кандидат", "настоящий", "настоящее", "данный", "данные", "информация",
}


def _stopwords() -> set[str]:
    try:
        words = STOPWORDS_PATH.read_text(encoding="utf-8").splitlines()
    except OSError:
        words = []
    return {word.strip().lower().replace("ё", "е") for word in words if word.strip()} | EXTRA_STOPWORDS


def _fallback_keywords(text: str, top_n: int, stopwords: set[str]) -> list[str]:
    tokens = [
        token.lower().replace("ё", "е")
        for token in TOKEN_RE.findall(text or "")
        if token.lower().replace("ё", "е") not in stopwords
        and not token.isdigit()
    ]
    counts = Counter(tokens)
    return [word for word, _ in counts.most_common(top_n)]


def extract_keywords(texts: list[str], top_n: int = 10) -> list[list[str]]:
    """Extract up to ``top_n`` terms for each text in a corpus.

    TF-IDF is calculated across the supplied batch. If scikit-learn is missing
    or a document is too short, a frequency-based fallback is used.
    """
    if top_n <= 0:
        return [[] for _ in texts]
    if not texts:
        return []

    stopwords = _stopwords()
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer

        vectorizer = TfidfVectorizer(
            lowercase=True,
            strip_accents=None,
            stop_words=list(stopwords),
            ngram_range=(1, 2),
            token_pattern=r"(?u)\b[А-Яа-яЁёA-Za-z][А-Яа-яЁёA-Za-z0-9+#.-]{2,}\b",
            max_features=5000,
            sublinear_tf=True,
        )
        matrix = vectorizer.fit_transform(texts)
        names = vectorizer.get_feature_names_out()
        output: list[list[str]] = []
        for row_index, text in enumerate(texts):
            row = matrix.getrow(row_index)
            ranked = sorted(zip(row.indices, row.data), key=lambda item: item[1], reverse=True)
            terms = [str(names[index]) for index, _ in ranked[:top_n]]
            if len(terms) < min(top_n, 10):
                for term in _fallback_keywords(text, top_n, stopwords):
                    if term not in terms:
                        terms.append(term)
                    if len(terms) >= top_n:
                        break
            output.append(terms[:top_n])
        return output
    except (ImportError, ValueError):
        return [_fallback_keywords(text, top_n, stopwords) for text in texts]
